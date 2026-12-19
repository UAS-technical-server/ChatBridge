from __future__ import annotations

import html
import re
from collections.abc import Iterable
from typing import Any, Optional

CQ_CODE = re.compile(r'\[CQ:([a-z_]+)(?:,([^\]]*))?]')
CI_CODE = re.compile(r'\[\[CICode,\s*(.*?)\]\]', re.IGNORECASE)


def _cq_params(raw: Optional[str]) -> dict[str, str]:
	if not raw:
		return {}
	params = {}
	for item in raw.split(','):
		key, separator, value = item.partition('=')
		if separator:
			params[key] = value.replace('&#44;', ',').replace('&#91;', '[').replace('&#93;', ']')
	return params


def _cq_to_text(match: re.Match[str], *, image_view: bool) -> str:
	message_type = match.group(1)
	params = _cq_params(match.group(2))
	if message_type == 'face':
		return '[表情:{}]'.format(params.get('id', '?'))
	if message_type == 'image':
		if image_view and (params.get('url') or params.get('file')):
			return '[[CICode, url={}, name={}]]'.format(
				params.get('url') or params.get('file'),
				params.get('summary') or '图片',
			)
		return '[图片:{}]'.format(params.get('summary') or params.get('file') or '?')
	if message_type == 'at':
		return '@{}'.format(params.get('name') or params.get('qq') or '?')
	if message_type == 'reply':
		return '[回复]'
	if message_type in ('record', 'video'):
		return '[媒体:{}]'.format(message_type)
	if message_type == 'file':
		return '[文件:{}]'.format(params.get('name') or '?')
	return '[{}]'.format(message_type)


def _segment_to_text(segment: dict[str, Any], *, image_view: bool) -> str:
	message_type = str(segment.get('type', ''))
	data = segment.get('data') or {}
	if message_type == 'text':
		return str(data.get('text', ''))
	if message_type == 'at':
		return '@{}'.format(data.get('name') or data.get('qq') or '?')
	if message_type == 'face':
		return '[表情:{}]'.format(data.get('id', '?'))
	if message_type == 'image':
		if image_view and (data.get('url') or data.get('file')):
			return '[[CICode, url={}, name={}]]'.format(
				data.get('url') or data.get('file'),
				data.get('summary') or '图片',
			)
		return '[图片:{}]'.format(data.get('summary') or data.get('file') or '?')
	if message_type == 'reply':
		return '[回复]'
	if message_type in ('record', 'video'):
		return '[媒体:{}]'.format(message_type)
	if message_type == 'file':
		return '[文件:{}]'.format(data.get('name') or '?')
	if message_type in ('json', 'xml'):
		return '[卡片:{}]'.format(message_type)
	if message_type == 'location':
		return '[位置:{}]'.format(data.get('title') or data.get('content') or '?')
	if message_type == 'share':
		return '[分享:{}]'.format(data.get('title') or '?')
	return '[{}]'.format(message_type or '未知消息')


def message_to_text(message: Any, *, image_view: bool = False) -> str:
	if message is None:
		return ''
	if isinstance(message, str):
		return html.unescape(
			CQ_CODE.sub(lambda match: _cq_to_text(match, image_view=image_view), message)
		).strip()
	if isinstance(message, dict):
		return _segment_to_text(message, image_view=image_view).strip()
	if isinstance(message, Iterable):
		segments = []
		for segment in message:
			if isinstance(segment, dict):
				segments.append(_segment_to_text(segment, image_view=image_view))
			elif segment is not None:
				segments.append(str(segment))
		return html.unescape(''.join(segments)).strip()
	return str(message).strip()


def sender_name(event: dict[str, Any]) -> str:
	sender = event.get('sender') or {}
	return str(sender.get('card') or sender.get('nickname') or event.get('user_id') or '未知用户')


def group_ids(event: dict[str, Any]) -> set[int]:
	values = [
		event.get('group_id'),
		(event.get('group') or {}).get('group_id') if isinstance(event.get('group'), dict) else None,
	]
	result = set()
	for value in values:
		try:
			result.add(int(value))
		except (TypeError, ValueError):
			continue
	return result


def message_event_id(event: dict[str, Any]) -> Optional[str]:
	message_id = event.get('message_id')
	if message_id is None:
		return None
	return '{}:{}:{}'.format(event.get('group_id', '?'), event.get('user_id', '?'), message_id)


def split_text(text: str, max_length: int) -> list[str]:
	if max_length <= 0:
		raise ValueError('max_length must be positive')
	text = text.strip()
	if not text:
		return []

	chunks = []
	remaining = text
	while len(remaining) > max_length:
		cut = remaining.rfind('\n', 0, max_length + 1)
		if cut <= 0:
			cut = remaining.rfind(' ', 0, max_length + 1)
		if cut <= 0:
			cut = max_length
		chunks.append(remaining[:cut].rstrip())
		remaining = remaining[cut:].lstrip()
	if remaining:
		chunks.append(remaining)
	return [chunk for chunk in chunks if chunk]


def _ci_params(raw: str) -> dict[str, str]:
	params = {}
	for item in raw.split(','):
		key, separator, value = item.partition('=')
		if separator:
			params[key.strip().lower()] = value.strip()
	return params


def text_to_segments(text: str) -> list[dict[str, Any]]:
	segments = []
	position = 0
	for match in CI_CODE.finditer(text):
		if match.start() > position:
			segments.append({'type': 'text', 'data': {'text': text[position:match.start()]}})
		params = _ci_params(match.group(1))
		url = params.get('url')
		if url:
			segments.append({
				'type': 'image',
				'data': {
					'file': url,
					'summary': params.get('name') or '图片',
				},
			})
		else:
			segments.append({'type': 'text', 'data': {'text': match.group(0)}})
		position = match.end()
	if position < len(text):
		segments.append({'type': 'text', 'data': {'text': text[position:]}})
	if not segments:
		return [{'type': 'text', 'data': {'text': text}}]
	return segments
