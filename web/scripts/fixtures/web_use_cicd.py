"""Replay the build command against a copy of the locally installed CI/CD plugin."""
import json
import shutil
import time
from app import deps, plugin_builder, settings

REQUEST = '核对构建切页光标'


def install_copy():
    app = 'anka-cicd'
    shutil.copytree(settings.PROJECT_ROOT / 'plugins' / app, settings.APP_PLUGINS_DIR / app,
                    ignore=shutil.ignore_patterns('.git', '__pycache__', 'node_modules'))
    # Serve the installed frontend bundle with its original backend and a disposable ledger/state.
    bundle = settings.PLUGIN_DIST_DIR / app
    settings.PLUGIN_DIST_DIR = settings.DATA_DIR.parent / 'bundles'
    shutil.copytree(bundle, settings.PLUGIN_DIST_DIR / app)
    (settings.PLUGIN_DIST_DIR / app / '.src-hash').write_text(plugin_builder._src_hash(app))
    deps.manager.service.ledger.mark('installed', app, kind='app', source='manifest')


def run(results):
    count = len(results)
    last = results[-1] if results else {}

    def call(tool, **args):
        return {'type': 'tool_call', 'tool': 'web_' + tool, 'args': args}

    def action(name, observation, **args):
        return call('app_action', name=name, observationId=observation['observationId'], json=json.dumps(args))

    if count == 0:
        yield call('open_app', appId='anka-cicd')
    elif count in (1, 3, 6, 8):
        yield call('observe')
    elif count == 2:
        yield action('navigate', last, view='deployments', section='testEnvironment')
    elif count in (4, 9):
        yield action('get_status', last)
    elif count in (5, 7):
        if count == 7:
            assert results[5].get('code') == 'observation_required'
        yield action('start_build', results[3] if count == 5 else last, applicationId='anka-app', branch='release')
    else:
        assert last['result']['view'] == 'pipelines', last
        assert results[7]['result']['recentPipelines'][0]['id'] == last['result']['recentPipelines'][0]['id']
        time.sleep(.6)  # Sample the actual pointer while the host waits between decisions.
        yield {'type': 'text', 'content': '构建切页验收通过'}
