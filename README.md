# Pre-Q-Day Watch: updates and site requests

[Pre-Q-Day Watch](https://spies-at-tamu.github.io/pre-q-day-watch/) checks about 15,000 websites every day for post-quantum key exchange and for P-256 keys in their certificate chains, which Chrome stops trusting on 15 March 2027. This repository is where you can follow it and ask it to follow your site.

## Get a weekly summary by email

Every Monday we publish a short summary as a [release](https://github.com/spies-at-tamu/pre-q-day-watch-updates/releases): how many sites still chain to a P-256 CA key, how that changed in a week, and which CAs and companies are behind most of it.

To get it by email, click **Watch** at the top of this page, choose **Custom**, tick **Releases** and click **Apply**. GitHub then emails you each new summary. To stop, choose **Participating and @mentions** under Watch.

Without a GitHub account you can follow the same summaries in a feed reader: <https://github.com/spies-at-tamu/pre-q-day-watch-updates/releases.atom>.

Other ways to follow the tracker:

- Daily changes (sites that moved to a new chain or turned on post-quantum key exchange): <https://spies-at-tamu.github.io/pre-q-day-watch/feed.xml>
- Key dates for your calendar: <https://spies-at-tamu.github.io/pre-q-day-watch/dates.ics>

## Ask us to follow a site

[Open a request](https://github.com/spies-at-tamu/pre-q-day-watch-updates/issues/new?template=request-site.yml) with one hostname. We check the site right away, reply on the issue with the result and add it to [requested.txt](requested.txt), the list we check once a day. From the next daily scan on, you can look the site up on the tracker.

- We make one TLS handshake with the site per day, the same as a browser opening it once. Nothing else is requested.
- Only public websites that answer HTTPS on port 443.
- Requested sites are kept apart from the tracker's fixed list and are not counted in its headline numbers.
- To stop tracking a site, open an issue and say so.

## Questions and corrections

Open an issue, or contact the [SPIES Lab](https://spies.engr.tamu.edu/).

© 2026 SPIES Lab, Texas A&M University.
