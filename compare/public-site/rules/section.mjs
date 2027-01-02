// "How does ARCI decide?" on the Research page: the idea behind every answer, and the two rules that use chance.
import {strict as assert} from "node:assert";
import {read} from "../shell.mjs";

const words = read("rules/words.js");
const {ROUNDS, GOOD, BAD, TICKETS, ALL, gap, apart, owner, shares} = Function(words + "\nreturn {ROUNDS, GOOD, BAD, TICKETS, ALL, gap, apart, owner, shares}")();

// What the page shows before anyone presses a button. The draws come from one fixed seed, as they fell.
const coins = [..."ONOONOON"].map(one => one === "O");
const drawn = TICKETS.map(() => 0);
for (let i = 0, state = 1; i < 1000; i++) {
  state = (state * 48271) % 2147483647;
  drawn[owner(Math.floor(state / 2147483647 * ALL))]++;
}
assert.equal(coins.length, ROUNDS);
assert.deepEqual([gap(coins), gap(coins.map(() => true)), ALL, apart(gap(coins)), apart(-4)], [-1, -4, 22, "1 task worse", "4 tasks worse"]);

const second = coins.filter(oldFirst => oldFirst).length; // how often the new version went second

export const script = `(() => {\n${words}const FIRST_COINS = ${JSON.stringify(coins)}, FIRST_DRAWS = ${JSON.stringify(drawn)};\n${read("rules/page.js")}})();\n`;

const pairs = (oldFirst, id, label) => `<div class="old-new"><span>Old</span><span>New</span><div class="pairs"${id ? ` id="${id}"` : ""} role="img" aria-label="${label}">${
  oldFirst.map((yes, i) => `<b${yes ? "" : ' class="turned"'} style="--i:${i}"><i style="--n:${GOOD}"></i><i style="--n:${BAD}"></i></b>`).join("")}</div></div>`;
const bars = (id, values, label) => `<div class="tasks" id="${id}" role="img" aria-label="${label}">${
  values.map((value, i) => `<b${TICKETS[i] > 1 ? ' class="open"' : ""}><i style="--share:${value.toFixed(2)}"></i></b>`).join("")}</div>`;
const tickets = `<p class="tickets" aria-hidden="true">${TICKETS.map(one => `<span>${one}</span>`).join(" ")}</p><p class="under">Tickets of each task</p>`;
const share = shares(drawn);

export const section = ({conditions}) => `<section class="rules" id="rules" aria-labelledby="rules-title">
<div class="rules-head"><h2 id="rules-title">How does ARCI decide?</h2>
<p>ARCI gives the same tasks to your old and your new AI agent, many times. You set a limit: how much worse the new one may be. For example, 10 more fails in 100 tasks, which we call 10 points. Then ARCI says ship (use the new one), stop (keep the old one) or can’t tell yet (it needs more runs).</p></div>

<div class="detail" id="method">
<div><h3>It plays a fair game</h3><p class="kind">The idea behind every answer</p></div>
<div>
<p>Think of a fair game: on average, nobody wins and nobody loses. 40 people bring $1 each, so $40 in all. Nobody can bet more than they have. So on average, <strong>at most 1 of the 40</strong> can ever get to $40.</p>
<p>ARCI plays such a game with your test results. Its score starts at 1, like the $1. If the new version is clearly within your limit, the score tends to grow. If the new version is worse than your limit, the score can grow by luck, like the money of a player. But luck brings it to 40 at most 1 time in 40. So when the score gets to 40, ARCI says ship.</p>
<p>A second score looks for the opposite: that the new version is worse than your limit. When it gets to 40, ARCI says stop. If your runs are used up before that, the answer is can’t tell yet. 40 is our choice: a higher number would be stricter, but need more runs.</p>
<figure class="forty"><div role="img" aria-label="40 dots. One of them is red.">${"<i></i>".repeat(39)}<i class="wrong"></i></div>
<figcaption>Say the new version is worse than your limit, and 40 teams test it with ARCI. On average, at most 1 of them (2.5%) gets a wrong “ship”.</figcaption></figure>
<p>It is the same the other way round. If the new version is within your limit, at most 1 of 40 teams gets a wrong “stop”.</p>
${conditions}
</div></div>

<div class="detail" id="coin">
<div><h3>Random Launch Order</h3><p class="kind">A coin decides which version goes first</p></div>
<div>
<p>In each round, both versions do all tasks, one version after the other. Sometimes the AI service has a bad minute: it is slow or makes more mistakes. If that comes during the second run, that version fails more tasks, although nothing is wrong with it. If this is always the new version, it gets the blame.</p>
<p>So chance decides who goes first, like a coin toss before each round. <strong>If both versions use the same service, a bad minute is now just as likely to hit the old one as the new one.</strong></p>
<figure class="toy">
<p class="truth">Here, both versions are the same. But the second run always gets a bad minute.</p>
<p class="how">One pair of bars is one round. The longer a bar, the more tasks pass.</p>
<p class="key"><span class="first">Goes first: ${GOOD} of 15 tasks pass</span><span class="second">Goes second, in a bad minute: ${BAD} of 15 pass</span></p>
<div class="two">
<div><h4>If the old version always goes first</h4>${pairs(coins.map(() => true), "", "8 rounds. The old version always goes first and has the good minute. The new one always has the bad minute.")}
<p class="found">The new version looks <strong>${apart(-4)}</strong></p></div>
<div><h4>If a coin decides</h4>${pairs(coins, "coins", "8 rounds. In some, the old version goes first and has the good minute, in the others the new one.")}
<p class="found">The new version looks <strong id="coin-gap">${apart(gap(coins))}</strong></p></div>
</div>
<div class="play" hidden><button type="button" id="toss">Try 100 more</button><p id="coin-all" aria-live="polite" aria-atomic="true">The new version went second ${second} of ${ROUNDS} times. That is luck.</p></div>
<figcaption>A made-up example. One try has ${ROUNDS} rounds. “Worse” and “better” are averages per round.</figcaption>
</figure>
<div class="sum"><h4>Why this works</h4>
<p>If the new version goes second, it looks ${GOOD - BAD} tasks worse. If it goes first, it looks ${GOOD - BAD} tasks better.</p>
<p class="maths"><span>−${GOOD - BAD}</span> and <span>+${GOOD - BAD}</span> make <span>0</span> on average</p>
<p>So on average, the bad minute helps neither version. One try can still be lucky or unlucky. That is why ARCI waits until its score is 40.</p>
<p>The default rule changes who goes first, too. But its 1 in 40 needs a steady service. The maths of this rule uses the coin. So its 1 in 40 also holds in good and bad minutes, as long as both versions use the same service and <a href="/research/random-launch-order/#when">a bad minute does not hide the loss</a>.</p></div>
<p class="links"><a href="/research/random-launch-order/">See it with real answers, and how sure we are</a></p>
</div></div>

<div class="detail" id="draw-one">
<div><h3>Random Case Draw</h3><p class="kind">A draw picks the next case (task)</p></div>
<div>
<p>Many tasks end the same way every time. Running them again and again tells you little, but you pay for it each time.</p>
<p>So ARCI does not run the whole list in every round. It draws one task, like a ticket from a hat, runs this one task with both versions, and puts the ticket back. <strong>Tasks that sometimes pass and sometimes fail get more tickets,</strong> because they tell ARCI more. ARCI learns from the results so far which tasks these are. Before the first draw, only the old version does all tasks once. A task that always ends the same way keeps a ticket too, because the new version may have broken it. And again, a coin decides which version goes first.</p>
<figure class="toy">
<p class="how">Here are 10 tasks. Four of them do not always end the same way. In this example, they get 4 tickets each.</p>
<p class="key"><span class="same">Always ends the same way: 1 ticket</span><span class="open">Sometimes passes, sometimes fails: 4 tickets</span></p>
<div class="two">
<div><h4>How often each task is drawn</h4>${bars("often", share.often, "10 tasks. The first six have 1 ticket each, the last four have 4. Those four are drawn about four times as often.")}${tickets}</div>
<div><h4>How much each task counts</h4>${bars("counts", share.counts, "The same 10 tasks. Each counts about as much as the others.")}<p class="under fair">Fair share: the same for every task</p></div>
</div>
<div class="play" hidden><button type="button" id="draw">Draw 1,000 more</button><p id="draw-all" aria-live="polite">1,000 draws so far</p></div>
<figcaption>A made-up example. The more draws, the closer each task gets to its fair share.</figcaption>
</figure>
<div class="sum"><h4>Why this works</h4>
<p>On average, a task with 4 tickets comes up 4 times as often. So each of its results counts a quarter.</p>
<p class="maths"><span>4 × ¼</span> is as much as <span>1 × 1</span></p>
<p>So over many draws, every task counts the same, however many tickets it has.</p>
<p>With every rule, the answer is about all your tasks together, not about each single one. But the other rules run each task in every round, so you can look at each one. Here is the price of this rule: it often stops before every task was drawn.</p></div>
<p class="links"><a href="/research/random-case-draw/">See it with real answers, and how sure we are</a></p>
</div></div>

<div class="detail" id="which-rule">
<div><h3>Which one should you use?</h3><p class="kind">Find the line that fits you</p></div>
<div><ul class="which">
<li><b>My AI service is steady, and I can run all tasks each time.</b><div><p><strong>The default rule</strong> No extra option</p><p>Both versions do all tasks in every round. It mostly needs fewer rounds than Random Launch Order.</p></div></li>
<li><b>Both versions use the same AI service, and it has good and bad minutes.</b><div><p><strong>Random Launch Order</strong> Add <code>--rule random-order</code></p><p>It also runs all tasks in every round, and mostly needs more rounds. A computer program has checked its proof, and the rule passed one live test with one AI model.</p></div></li>
<li><b>Most of my tasks end the same way every time, and I want fewer runs.</b><div><p><strong>Random Case Draw</strong> Add <code>--rule random-cases</code></p><p>Your command must be able to run one task alone, and you give both versions <a href="/research/random-case-draw/#when">as two commands</a>, not with <code>--against</code>. It copes with good and bad minutes, too. It is new: a computer program has checked its proof, and there is <a href="/research/live-test/">one live test</a>. It kept all five of our promises, and ARCI gave no wrong answer in the 84 planned tests. In 294 extra tests so far, it gave one wrong answer, and 22 times it could not tell.</p></div></li>
</ul>
<p><strong>Not sure?</strong> Take the default rule. If your service is often busy or slow, or you share a rate limit with others, take Random Launch Order.</p>
<p><strong>Two lines fit you?</strong> The last two rules both cope with bad minutes. Random Case Draw is made to need fewer runs. In the planned tests of its live test, it needed 23% to 44% fewer on average than the default rule, which a program played on recorded exams. Close to your limit, it can need more. And your command has to run one task alone.</p>
<p>No outside specialist has checked ARCI’s proofs yet. And every rule can be fooled if a service is down, so that nearly nothing works. <a href="#service-down">See what to do then</a>. If only one version uses the service, for example because you switch to another model, no rule can make up for its bad minutes.</p>
</div></div>
</section>`;
