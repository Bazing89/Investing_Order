# Cloudflare deployment

This repository is an Expo Router application. The Cloudflare Worker named
`investing-order` serves the web export as static assets; it is not the API
Worker and does not need a D1 database.

## Build and deploy

1. Install dependencies with `npm ci`.
2. Set the public Supabase build variables in the local environment (or the
   environment used for the build):
   - `EXPO_PUBLIC_SUPABASE_URL`
   - `EXPO_PUBLIC_SUPABASE_KEY` (or the legacy
     `EXPO_PUBLIC_SUPABASE_ANON_KEY`)
3. Build the static web export: `npm run build:web`.
4. Deploy the generated `dist/` directory to the existing Worker:
   `npx wrangler deploy`.

The Expo web output is configured as `static` because a static-assets Worker
cannot serve Expo's server-rendered output. The Wrangler configuration uses the
existing production Worker name, `investing-order`, and SPA fallback for client-side routes.

Do not put a Supabase service-role key in an `EXPO_PUBLIC_*` variable. Public
client keys are included in the browser bundle by design.
