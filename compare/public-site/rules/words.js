// The two small games on the Research page. The build writes their first texts with this file, and the page the later ones.
const ROUNDS = 8, TASKS = 15, GOOD = 14, BAD = 10; // tasks that pass in a good minute, and in a bad one
const TICKETS = [1, 1, 1, 1, 1, 1, 4, 4, 4, 4]; // of each task; the last four sometimes pass and sometimes fail
const ALL = TICKETS.reduce((sum, one) => sum + one, 0);

// How much better the new version looks, in tasks a round. Both versions are the same.
const gap = (oldFirst) => oldFirst.reduce((sum, yes) => sum + (yes ? BAD - GOOD : GOOD - BAD), 0) / oldFirst.length;
function apart(tasks) {
  const size = Math.round(Math.abs(tasks) * 10) / 10; // the same for a loss and a gain
  return size ? `${size} task${size === 1 ? "" : "s"} ${tasks < 0 ? "worse" : "better"}` : "just as good";
}

// Which task has this ticket.
function owner(ticket) {
  let task = 0;
  for (let left = ticket; left >= TICKETS[task]; task++) left -= TICKETS[task];
  return task;
}
// The share of each task in percent: of all draws, and after a result counts less the more tickets its task has.
function shares(drawn) {
  const all = drawn.reduce((sum, one) => sum + one, 0), counted = drawn.map((one, i) => one / TICKETS[i]);
  const whole = counted.reduce((sum, one) => sum + one, 0);
  return {often: drawn.map((one) => 100 * one / all), counts: counted.map((one) => 100 * one / whole)};
}
