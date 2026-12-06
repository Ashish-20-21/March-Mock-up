// Every constant the owner may want to change lives in this one file.

// UPSC-style marking. These are REFERENCE VALUES ONLY: they are not confirmed by the owner.
// Check them against the current UPSC notification before relying on "UPSC-style marks".
// negativeFraction is the share of a question's marks deducted for a wrong answer.
export const MARKING = {
  gs1: { perCorrect: 2, negativeFraction: 1 / 3 },
  csat: { perCorrect: 2.5, negativeFraction: 1 / 3 },
};

// Defaults for the Mixed Test / custom test setup screen.
export const TEST_DEFAULTS = {
  count: 100,
  timer: false,             // timer is optional and off by default
  minutesPerQuestion: 1.2,  // 100 questions -> 120 minutes
  upscMarks: false,
  preferUnattempted: true,
  pool: 'gs1',              // preselected pool (falls back to whatever is imported)
};

// Exam date and start time shown as a countdown on the home screen.
// `at` is the start time in Indian Standard Time (+05:30), so the count is right on any device clock zone.
export const EXAM_DATE = { at: '2027-05-23T09:30:00+05:30', label: 'Prelims' };

export const EXAM_NAMES = { gs1: 'GS Paper I', csat: 'CSAT (Paper II)', mains: 'Mains' };
export const PRELIMS = ['gs1', 'csat'];
export const SCHEMA_VERSION = 1;

// Questions whose answer exists but which the book printed incompletely.
// They stay readable in practice but are left out of tests and scoring.
export const UNSCORABLE_REASONS = [
  'options_missing_in_source',
  'passage_missing_in_source',
  'key_conflicts_with_explanation',
  'human_marked_wrong',
];

// What the learner is told about a flagged question. Codes not listed here are not shown.
export const REASON_TEXT = {
  dropped_by_upsc: 'UPSC dropped this question from its official key, so it has no answer and is not scored.',
  no_explanation_entry: 'The book has no solution for this question, so it is not scored.',
  no_answer_letter: 'The book’s solution does not state an answer letter, so it is not scored.',
  passage_missing_in_source: 'The book does not print the passage for this question. It is left out of tests.',
  options_missing_in_source: 'The book prints this question without options (a)–(d). It is left out of tests.',
  key_conflicts_with_explanation: 'The book’s answer line and its worked solution disagree. It is left out of tests until checked against the official UPSC key.',
  human_marked_wrong: 'Marked as possibly wrong during review. It is left out of tests.',
  option_label_duplicated_in_source: 'The book prints one option label twice here. Check the original.',
  stem_exponent_lost_in_source: 'The book’s question text lost its exponents; the solution shows them.',
  explanation_belongs_to_other_question: 'The book prints the explanation of a different question here. The answer key itself is correct.',
  explanation_may_be_truncated: 'The printed solution may be cut off.',
  options_in_figure: 'The four options are drawn in the figure.',
  option_count: 'Some options could not be read cleanly. Check the original.',
  year_missing: 'The year tag could not be read.',
};
