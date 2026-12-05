import re
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    LBRACE = auto()
    RBRACE = auto()
    STRING = auto()
    WORD = auto()
    WHITESPACE = auto()
    INCLUDE = auto()
    BASE = auto()
    COMMENT = auto()
    CONDITIONAL = auto()


@dataclass
class Token:
    type: TokenType
    value: str
    position: int


class TokenizerError(ValueError):
    def __init__(self, message: str, position: int) -> None:
        self.message = message
        self.position = position
        super().__init__(f"{position}: {message}")


_TOKEN_PATTERNS = [
    r"(?P<WHITESPACE>\s+)",
    r"(?P<COMMENT>//[^\n]*)",
    r"(?P<LBRACE>\{)",
    r"(?P<RBRACE>\})",
    r'(?P<STRING>"[^"]*")',
    r'(?P<WORD>[^\s{}"]+)',
]
_TOKEN_PATTERN = re.compile("|".join(_TOKEN_PATTERNS))
_DIRECTIVES = {"#include": TokenType.INCLUDE, "#base": TokenType.BASE}


def tokenize(text: str) -> Iterator[Token]:
    position = 1 if text.startswith("\ufeff") else 0
    while position < len(text):
        match = _TOKEN_PATTERN.match(text, position)
        if match is None:
            raise TokenizerError("Не закрыта кавычка", position)

        group = match.lastgroup
        assert group is not None

        token_type = TokenType[group]
        value = match.group()

        if token_type is TokenType.WORD:
            if value.startswith("[") and value.endswith("]"):
                token_type = TokenType.CONDITIONAL
            else:
                token_type = _DIRECTIVES.get(value.lower(), TokenType.WORD)

        yield Token(token_type, value, position)
        position = match.end()
