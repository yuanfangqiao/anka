export class WebUseActionError extends Error {
  constructor(readonly code: string, message: string) {
    super(message)
  }
}
