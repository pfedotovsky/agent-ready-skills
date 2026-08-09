# Tiny monorepo

`packages/api` owns validation. `packages/web` formats the result for clients.
The web package may depend on api; api must not depend on web.
