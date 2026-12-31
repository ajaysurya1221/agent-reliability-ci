// What the picture says about one draw. The build writes the first view with it, and the page the later ones.
// A draw is one digit for each task (how often it was drawn, a is 10 and b is 11), and then the rounds of the two older rules.
function readDraw(text) {
  const [, drawn, plain, order] = text.match(/^([0-9a-z]+) (\d+) (\d+)$/), each = [...drawn].map((one) => parseInt(one, 36));
  const pairs = each.reduce((sum, one) => sum + one, 0), whole = (rounds) => each.length * (1 + 2 * rounds);
  return {each, pairs, rounds: {plain: +plain, order: +order}, runs: {cases: each.length + 2 * pairs, plain: whole(+plain), order: whole(+order)}};
}
const count = (number) => number.toLocaleString("en-US");
const seen = ({each, pairs, rounds}) => `${each.length} tasks as columns of dots. With Random Case Draw, single tasks were drawn, ${pairs} pairs of runs in all, and ${each.filter((one) => !one).length} tasks were never drawn. With the default rule, every task ran in each of ${rounds.plain} rounds, and with Random Launch Order in each of ${rounds.order}.`;
