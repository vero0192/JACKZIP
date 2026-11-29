// Shared typed error without importing the local SQLite engine into production.
export class AccessError extends Error {constructor(status,code,message='Access unavailable.') {super(message);this.status=status;this.code=code;}}
