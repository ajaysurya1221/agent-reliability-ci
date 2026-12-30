// What the picture says about one order of the 40 rounds. The build writes the first texts with it, and the page the later ones.
// A draw is ten hex digits, one bit for each round (1: the old version ran first), and then two answers with their round.
function readDraw(text) {
  const [, order, ...answers] = text.match(/^([0-9a-f]{10})([sct])(\d+)([sct])(\d+)$/);
  return {oldFirst: [...order].flatMap((digit) => [8, 4, 2, 1].map((bit) => (parseInt(digit, 16) & bit) > 0)),
    rule: {said: answers[0], round: +answers[1]}, standard: {said: answers[2], round: +answers[3]}};
}
// How many percent of the tasks passed on each side, over all rounds.
function passed(oldFirst, first, second, tasks) {
  const side = (old) => Math.round(100 * oldFirst.reduce((sum, yes, i) => sum + (yes === old ? first[i] : second[i]), 0) / (oldFirst.length * tasks));
  return {old: side(true), fresh: side(false)};
}
// "It" is the new version, from the sentence above.
const ran = (oldFirst) => `It ran second in ${oldFirst.every(Boolean) ? "all" : oldFirst.filter(Boolean).length + " of"} ${oldFirst.length} rounds.`;
function looks({old, fresh}) {
  const apart = Math.abs(fresh - old);
  return apart ? `The new version looks ${apart} point${apart > 1 ? "s" : ""} ${fresh < old ? "worse" : "better"}.` : "The new version looks the same.";
}
const BIG = {s: "Ship", c: "Can’t tell", t: "Stop"};
const after = ({said, round}) => ({s: `after round ${round}. That is right.`, t: `after round ${round}. That is wrong.`,
  c: `after all ${round} rounds.`})[said];
const beside = (rule, {said, round}) => "ARCI’s default rule " + ({s: rule.said === "s" ? `says ship too, after round ${round}.` : `says ship, after round ${round}. That is right.`,
  t: `says stop, after round ${round}. That is wrong.`, c: `can’t tell${rule.said === "c" ? " either" : ""}, after all ${round} rounds.`})[said];
