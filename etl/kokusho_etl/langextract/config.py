"""Explicit model configuration; credentials never enter an artifact identity."""
import math
import os
from dataclasses import asdict, dataclass, field
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    base_url: str | None = None
    workers: int = 2
    passes: int = 1
    max_char_buffer: int = 6000
    overlap: int = 1000
    requests_per_minute: float = 30
    retries: int = 3
    timeout: float = 120
    input_usd_per_million: float | None = None
    output_usd_per_million: float | None = None
    api_key: str | None = field(default=None, repr=False, compare=False)

    def __post_init__(self):
        if self.provider not in {'openai', 'openai-compatible', 'gemini', 'ollama', 'dialogue'}:
            raise ValueError('Unsupported LX_PROVIDER')
        if self.provider == 'dialogue' and (self.base_url or self.api_key):
            raise ValueError('Dialogue uses local prompt files only')
        if not self.model or len(self.model) > 200 or any(ord(c) < 32 for c in self.model):
            raise ValueError('Set LX_MODEL or --model to an explicit model ID')
        for name, low, high in [('workers', 1, 16), ('passes', 1, 5),
                                ('max_char_buffer', 256, 100000), ('retries', 0, 8)]:
            value = getattr(self, name)
            if type(value) is not int or not low <= value <= high:
                raise ValueError('Invalid extraction setting: ' + name)
        if type(self.overlap) is not int or not 0 < self.overlap < self.max_char_buffer / 2:
            raise ValueError('Overlap must be positive and less than half the buffer')
        for name in ('requests_per_minute', 'timeout'):
            value = getattr(self, name)
            if not math.isfinite(value) or value <= 0:
                raise ValueError('Invalid extraction setting: ' + name)
        for rate in (self.input_usd_per_million, self.output_usd_per_million):
            if rate is not None and (not math.isfinite(rate) or rate < 0):
                raise ValueError('Cost rates must be nonnegative finite USD values')
        if self.base_url:
            url = urlsplit(self.base_url)
            if (url.scheme not in {'https', 'http'} or not url.hostname or
                    url.username or url.password or url.query or url.fragment):
                raise ValueError('Model URL must not contain credentials, query, or fragment')
        if self.provider == 'openai-compatible' and not self.base_url:
            raise ValueError('OpenAI-compatible provider requires LX_BASE_URL or --base-url')

    def public(self):
        return {key: value for key, value in asdict(self).items() if key != 'api_key'}

    def require_credentials(self):
        if self.provider not in {'ollama','dialogue'} and not self.api_key:
            raise ValueError('Model API key is not configured; set GEMINI_API_KEY, OPENAI_API_KEY, or LX_API_KEY in the environment')


def from_environment(args, environ=None):
    env = os.environ if environ is None else environ
    provider = args.provider or env.get('LX_PROVIDER') or 'openai'
    model = args.model or env.get('LX_MODEL', '')
    values = {'provider': provider, 'model': model,
              'base_url': args.base_url or env.get('LX_BASE_URL') or None}
    for name, cast in [('workers', int), ('passes', int), ('max_char_buffer', int),
                       ('overlap', int), ('requests_per_minute', float),
                       ('retries', int), ('timeout', float),
                       ('input_usd_per_million', float), ('output_usd_per_million', float)]:
        value = getattr(args, name, None)
        if value is None: value = env.get('LX_' + name.upper())
        if value not in (None, ''):
            try: values[name] = cast(value)
            except (TypeError, ValueError): raise ValueError('Invalid extraction setting: ' + name) from None
    if provider == 'dialogue':
        values['base_url'] = args.base_url
    else:
        values['api_key'] = env.get('LX_API_KEY') or env.get('GEMINI_API_KEY' if provider == 'gemini' else 'OPENAI_API_KEY')
    return Settings(**values)
