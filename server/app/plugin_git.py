"""Download a Git plugin, then hand it to the normal installation flow."""

import logging
import os
import re
import subprocess
import tempfile
from collections.abc import Collection
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from . import settings
from .folder_scanner import inspect_folder
from .plugin_service import PluginService, ServiceError
from .schemas import InstallResult

log = logging.getLogger('agentos.plugin_git')


@dataclass
class GitCheckout:
    temporary: tempfile.TemporaryDirectory
    folder: Path
    plugin_id: str


def _repository_name(url: str) -> str:
    try:
        parts = urlsplit(url)
        name = parts.path.rstrip('/').rsplit('/', 1)[-1].removesuffix('.git')
        if (len(url) <= 2048 and parts.scheme == 'https' and parts.hostname and parts.username is None
                and not parts.query and not parts.fragment and '\\' not in url
                and not any(c.isspace() or ord(c) < 32 for c in url)
                and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]*', name)):
            return name
    except ValueError:
        pass
    raise ServiceError('请输入不含凭据的 HTTPS Git 仓库地址', code='E_GIT_URL')


def _clone(url: str, checkout: Path) -> None:
    env = dict(os.environ, GIT_ALLOW_PROTOCOL='https', GIT_TERMINAL_PROMPT='0',
               GIT_ASKPASS='')
    try:
        result = subprocess.run(
            ['git', '-c', 'credential.helper=', '-c', 'core.askPass=', 'clone',
             '--depth', '1', '--no-recurse-submodules', '--', url, str(checkout)],
            env=env, capture_output=True, text=True, errors='replace', timeout=120)
    except FileNotFoundError as e:
        raise ServiceError('服务端未安装 Git', code='E_GIT_UNAVAILABLE') from e
    except subprocess.TimeoutExpired as e:
        raise ServiceError('下载仓库超时，请稍后重试', code='E_GIT_CLONE_FAILED') from e
    if result.returncode:
        log.warning('git clone 失败（%s）：%s', result.returncode, result.stderr[-500:])
        raise ServiceError('下载仓库失败，请检查地址、访问权限和服务端网络',
                           code='E_GIT_CLONE_FAILED')


def prepare_git(plugins_dir: Path, url: str) -> GitCheckout:
    url = url.strip()
    repo_name = _repository_name(url)
    try:
        plugins_dir.mkdir(parents=True, exist_ok=True)
        # Checkout one level below the temporary directory so it is invisible to discovery.
        with ExitStack() as cleanup:
            temporary = tempfile.TemporaryDirectory(prefix='.anka-git-', dir=plugins_dir)
            cleanup.callback(temporary.cleanup)
            checkout = Path(temporary.name) / repo_name
            _clone(url, checkout)
            manifest = inspect_folder(checkout, check_id=False)
            if manifest is None:
                raise ServiceError('仓库根目录缺少 plugin.json 或可用的静态页入口',
                                   code='E_MANIFEST_FIELD')
            if not manifest.ok:
                raise ServiceError('；'.join(manifest.errors), code=manifest.codes[0])
            name = manifest.id
            if manifest.system or not re.fullmatch(r'[a-z0-9][a-z0-9_-]*', name):
                raise ServiceError('仓库必须使用有效的应用插件 ID', code='E_MANIFEST_FIELD')

            cleanup.pop_all()
            return GitCheckout(temporary, checkout, name)
    except OSError as e:
        raise _storage_error() from e


def _storage_error() -> ServiceError:
    log.exception('无法保存 Git 插件')
    return ServiceError('无法保存插件文件，请检查服务端插件目录权限',
                        code='E_GIT_STORAGE')


def install_git(service: PluginService, checkout: GitCheckout,
                reserved_ids: Collection[str]) -> InstallResult:
    name = checkout.plugin_id
    destination = service.plugins_dir / name
    try:
        with checkout.temporary:
            if service.is_installed(name):
                raise ServiceError(f'插件「{name}」已安装', code='E_ALREADY_INSTALLED', plugin=name)
            if (name in reserved_ids or (settings.SYSTEM_PLUGINS_DIR / name / 'plugin.json').is_file()
                    or destination.exists() or destination.is_symlink()):
                raise ServiceError(f'插件「{name}」与现有插件或目录同名，请在列表中检查',
                                   code='E_PLUGIN_EXISTS', plugin=name)
            checkout.folder.rename(destination)
    except OSError as e:
        raise _storage_error() from e

    # Keep the validated checkout for the usual local install retry if build/load fails.
    return service.install(name)
