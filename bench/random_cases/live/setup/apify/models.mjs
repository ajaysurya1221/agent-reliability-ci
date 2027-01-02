// The models that this set-up knows: whose API answers, what a token costs, and the sentence that names the model.
// A model that is not in this table is refused before the first call.
// Prices: US dollars per million tokens on 31 Dec 2026 (platform.claude.com/docs/en/about-claude/pricing,
// developers.openai.com/api/docs/pricing). One row for each prompt length: [up to so many input tokens, input,
// cache write (5 minutes at Anthropic, 30 minutes at OpenAI), cache read, output].
export const MODELS = {
    // The sentences are what the maintainers' code (Agent SDK 0.3.347) writes for these model ids, see capture.sh.
    // Its version is older than Sonnet 5.6, so it knows no name and no date for it.
    'claude-haiku-5-5': {
        company: 'Anthropic',
        sentence: 'You are powered by the model named Haiku 5.5. The exact model ID is claude-haiku-5-5. Assistant knowledge cutoff is June 2026.',
        prices: [[100_000, 0.1, 0.125, 0.01, 0.5], [Infinity, 0.5, 0.625, 0.05, 2.5]],
    },
    'claude-sonnet-5-6': {
        company: 'Anthropic',
        sentence: 'You are powered by the model claude-sonnet-5-6.',
        prices: [[Infinity, 2, 2.5, 0.1, 10]],
    },
    'gpt-6-luna': {
        company: 'OpenAI',
        sentence: 'You are powered by the model gpt-6-luna.',
        prices: [[272_000, 0.1, 0.125, 0.01, 0.5], [Infinity, 0.2, 0.25, 0.02, 0.75]],
    },
    'gpt-6.1-terra': {
        company: 'OpenAI',
        sentence: 'You are powered by the model gpt-6.1-terra.',
        prices: [[272_000, 1, 1.25, 0.05, 5], [Infinity, 2, 2.5, 0.1, 7.5]],
    },
};
const KINDS = ['input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens'];

/** The name in the table for the name in an answer, which may end with a date. Undefined for an unknown model. */
export function known(name) {
    return [name, String(name).replace(/-\d{4}-?\d{2}-?\d{2}$/, '')].find((n) => Object.hasOwn(MODELS, n));
}

/** Dollars of one answer. `usage` counts each token once. An unknown model costs as much as the dearest one here. */
export function dollars(name, usage) {
    const prompt = KINDS.slice(0, 3).reduce((sum, kind) => sum + usage[kind], 0);
    const cost = ({ prices }) => {
        const row = prices.find(([upTo]) => prompt <= upTo);
        return KINDS.reduce((sum, kind, i) => sum + (usage[kind] * row[i + 1]) / 1e6, 0);
    };
    const model = known(name);
    return model ? cost(MODELS[model]) : Math.max(...Object.values(MODELS).map(cost));
}
