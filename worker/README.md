# Free conversation on your own site (Cloudflare Workers AI)

On claude.ai, Acharya talks through Claude. On your own site (GitHub Pages) it can talk through **Gemma**, a free
open model from Google that runs on Cloudflare Workers AI. No API key is needed: the model runs on your own free
Cloudflare account. This folder holds the small Worker that connects the two.

## Set it up in the Cloudflare dashboard (about 10 minutes, no command line)

1. Sign up or log in at **dash.cloudflare.com** (the free plan is enough).
2. Open **Workers & Pages** and choose **Create** → **Create Worker** (start from "Hello World").
   Name it `geeta-voice` and press **Deploy**.
3. Press **Edit code**, delete everything in `worker.js` there, paste the whole of `worker/worker.js` from this
   repository, and press **Deploy**.
4. Go back to the Worker and open **Settings** → **Bindings** → **Add binding** → **Workers AI**.
   Set the variable name to `AI` (capital letters) and save.
5. In **Settings** → **Variables and Secrets**, add a text variable `ALLOWED_ORIGIN` with the value
   `https://anandu-kp.github.io` and save. This stops other websites from using your free allowance.
6. Copy the Worker's address from its overview page. It looks like `https://geeta-voice.<your-name>.workers.dev`.
7. In this repository, edit `config.js` and put the address between the quotes:
   `window.GITA_AI_URL = 'https://geeta-voice.<your-name>.workers.dev';` then commit.

After GitHub Pages updates (about a minute), the grey line under the options says
"Conversation by Gemma, a free open model on Cloudflare Workers AI".

Command-line alternative: in this folder run `npx wrangler login` and `npx wrangler deploy` (uses `wrangler.toml`).

## Cost and limits
- On the **Workers Free plan**, Workers AI includes a daily free allowance (counted in "neurons"). When it runs
  out, the Worker answers "quota" until it resets the next day (UTC), and the page answers with a verse instead.
  It never charges you on the free plan. On a paid Workers plan, usage beyond the allowance is billed.
- How many replies fit depends on their length; you can see the exact usage under **AI** → **Workers AI** in the
  dashboard. Each visitor is also limited to 8 messages a minute and 80 a day.

## Quality
Gemma replies are good, but not as good as Claude's, especially in Malayalam. The verses stay safe either way:
the model may only point to verses the app gives it, and the app shows the verse text from its own library.
To try another model, add a text variable `MODEL`, for example `@cf/meta/llama-3.3-70b-instruct-fp8-fast`
(larger, uses the allowance faster).
