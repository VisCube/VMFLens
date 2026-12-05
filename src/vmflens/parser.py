from collections.abc import Iterator
from dataclasses import dataclass

from .tokenizer import Token, TokenType


_TEXT_TOKENS = {TokenType.STRING, TokenType.WORD}
_DIRECTIVE_TOKENS = {TokenType.INCLUDE, TokenType.BASE}
_IGNORED_TOKENS = {TokenType.WHITESPACE, TokenType.COMMENT, TokenType.CONDITIONAL}


@dataclass
class KeyValue:
    key: str
    value: str | list["KeyValue"]


class ParserError(ValueError):
    def __init__(self, message: str, position: int) -> None:
        self.message = message
        self.position = position
        super().__init__(f"{position}: {message}")


def parse(tokens: Iterator[Token]) -> list[KeyValue]:
    significant_tokens = (token for token in tokens if token.type not in _IGNORED_TOKENS)
    return _parse_entries(significant_tokens)


def _parse_entries(
    tokens: Iterator[Token], block_start: int | None = None
) -> list[KeyValue]:
    entries: list[KeyValue] = []
    for token in tokens:
        if token.type is TokenType.RBRACE:
            if block_start is None:
                raise ParserError("Лишняя закрывающая скобка", token.position)
            return entries

        if token.type in _DIRECTIVE_TOKENS:
            path = _check_directive(token, next(tokens, None))
            entries.append(KeyValue(token.value, _text_value(path)))
            continue

        key = _check_key(token)
        value_token = _check_value(next(tokens, None), token)

        if value_token.type is TokenType.LBRACE:
            try:
                entries.append(KeyValue(key, _parse_entries(tokens, value_token.position)))
            except RecursionError as error:
                raise ParserError("Превышена максимальная вложенность", value_token.position) from error
            continue

        entries.append(KeyValue(key, _text_value(value_token)))

    if block_start is not None:
        raise ParserError("Не закрыт блок", block_start)

    return entries


def _check_directive(directive: Token, path: Token | None) -> Token:
    if path is None:
        raise ParserError(f"{directive.value} не имеет пути", directive.position + len(directive.value))
    if path.type not in _TEXT_TOKENS:
        raise ParserError(f"Некорректный путь {directive.value}", path.position)
    return path


def _check_key(token: Token) -> str:
    if token.type not in _TEXT_TOKENS:
        raise ParserError(f"Недопустимый ключ {token.value}", token.position)
    if not (key := _text_value(token)):
        raise ParserError("Пустой ключ", token.position)
    return key


def _check_value(value: Token | None, key: Token) -> Token:
    if value is None:
        raise ParserError(f"Ключ {key.value} не имеет значения", key.position + len(key.value))
    if value.type not in _TEXT_TOKENS and value.type is not TokenType.LBRACE:
        raise ParserError(f"Недопустимое значение {value.value}", value.position)
    return value


def _text_value(token: Token) -> str:
    return token.value[1:-1] if token.type is TokenType.STRING else token.value
