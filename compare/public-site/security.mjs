// The page for the questions that a security team asks first, and the file for people who find a problem.
import {code, withCopy} from "./copy.mjs";
import {footer, github, hash, header, origin, read, theme} from "./shell.mjs";
import {version} from "../build.mjs";

export const route = "/security/";
const title = "Security and privacy: what ARCI sends, signs and trusts | ARCI";
const description = "ARCI runs on your computer, has no telemetry and needs no account. See how to check a release, what this website keeps and how to report a problem.";
const report = github + "/security/advisories/new", policy = github + "/blob/main/SECURITY.md";
const wheel = `agent_reliability_ci-${version}-py3-none-any.whl`;

export const securityPage = () => withCopy(`<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'">
<title>${title}</title>
<meta name="description" content="${description}">
<link rel="canonical" href="${origin + route}">
<link rel="icon" href="/favicon.png">
<meta property="og:url" content="${origin + route}">
<meta property="og:title" content="Your tests stay with you">
<meta property="og:description" content="${description}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="ARCI">
<meta property="og:image" content="${origin}/social-card.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<style>
${theme}${read("prose.css")}${read("article.css")}</style>
</head><body>
<a class="skip" href="#main">Skip to content</a>
${header(route)}
<main id="main"><article>
<div class="band"><h1>Your tests stay with you</h1><p class="lede">ARCI runs on your computer or in your CI. It has no telemetry, needs no account and sends nothing to us.</p></div>
<h2>What leaves your computer?</h2>
<p>Nothing goes to us. ARCI starts the commands that you give it, reads their results and writes its records on your own disk. Your agent still talks to the services that you chose, for example a model provider, and they see what your agent sends them.</p>
<p>One optional part of ARCI passes model requests on, so that it can record them. It sends them only to the address that you write into the file for that test. <a href="${github}/blob/main/docs/TRUST_MODEL.md">What ARCI trusts, and what it does not</a></p>
<h2>What does this website keep?</h2>
<p>Nothing about you. There are no cookies, no analytics and no requests to other sites. If you open result files in <a href="/compare/">Compare</a>, your browser reads them in the tab. The page has a rule that blocks every outgoing connection, and your results are gone when you close the tab.</p>
<p>The site is delivered by Cloudflare, which handles your requests as every web host does.</p>
<h2>How do I check a release?</h2>
<p>GitHub builds each file on PyPI from the public code. The file carries a signed note that names the project it came from. You can check that note yourself:</p>
${code(`pip install pypi-attestations
pypi-attestations verify pypi \\
  --repository ${github} \\
  pypi:${wheel}`)}
<p>It prints <code>OK</code> and the name of the file. The <a href="${github}/releases">release notes</a> also list the <span class="nw">SHA-256</span> checksums. ARCI needs two packages, pydantic and PyYAML, and what they bring with them.</p>
<h2>Is ARCI a sandbox?</h2>
<p>No. It runs your commands with your own rights, like any test runner. Do not use it to try out code that you do not trust.</p>
<h2>I found a security problem</h2>
<p>Please <a href="${report}">report it privately on GitHub</a>, not in a public issue. One person maintains ARCI and reads every report, but cannot promise a time for the answer. <a href="${policy}">The full policy</a></p>
</article></main>
${footer(route)}
</body></html>
`);

// RFC 9116. Renew the last day once a year.
export const securityText = `Contact: ${report}
Expires: 2027-12-30T00:00:00Z
Preferred-Languages: en
Canonical: ${origin}/.well-known/security.txt
Policy: ${policy}
`;
