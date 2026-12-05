/** Turkish locative/ablative suffix for a clock time as it is read aloud ("13:45’te", "14:20’den"). */
const ONES = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"];
const TENS = ["", "on", "yirmi", "otuz", "kırk", "elli"];
const HARD = new Set("çfhkpsşt");
const BACK = new Set("aıou");

function spokenLastWord(value: number): string {
  if (value === 0) return ONES[0];
  return value % 10 ? ONES[value % 10] : TENS[Math.floor(value / 10)] ?? ONES[0];
}

function suffix(time: string, kind: "de" | "den"): string {
  const [hour, minute] = time.split(":").map((part) => Number.parseInt(part, 10));
  const word = minute ? spokenLastWord(minute) : spokenLastWord(hour % 24 || 0);
  const vowel = [...word].reverse().find((char) => "aeıioöuü".includes(char)) ?? "e";
  const consonant = HARD.has(word.at(-1) ?? "") ? "t" : "d";
  return `${consonant}${BACK.has(vowel) ? "a" : "e"}${kind === "den" ? "n" : ""}`;
}

/** "13:45" → "13:45’te" */
export const atClock = (time: string) => `${time}’${suffix(time, "de")}`;
/** "14:20" → "14:20’den" */
export const sinceClock = (time: string) => `${time}’${suffix(time, "den")}`;
