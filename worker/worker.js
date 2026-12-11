// Starts the premarket-card GitHub workflow on time (GitHub's own scheduler runs late or not at all).
// Cron triggers (UTC): 45 11 * * 1-5 and 45 12 * * 1-5. One of them is 7:45 AM ET whether or not
// daylight saving is on; the bot skips the other one (outside 7:40-9:25 ET, or already posted today).
// Needs one secret: GH_TOKEN, a fine-grained token for buyittradeit-spec/premarket-card with Actions: Read and write.
const URL_ = "https://api.github.com/repos/buyittradeit-spec/premarket-card/actions/workflows/card.yml/dispatches";

async function start(env) {
  const r = await fetch(URL_, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "premarket-card-timer",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({ ref: "main", inputs: { force: "false", dry_run: "false" } }),
  });
  return `${r.status} ${await r.text()}`;
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(start(env).then((s) => console.log("dispatch:", s)));
  },
  // Visiting the worker's URL just shows it's alive; it never starts the bot.
  async fetch() {
    return new Response("premarket-card timer is running. It starts the bot at 7:45 AM ET on weekdays.");
  },
};
