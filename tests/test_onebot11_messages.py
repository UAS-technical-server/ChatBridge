from chatbridge.impl.onebot11.messages import group_ids, message_to_text, split_text, text_to_segments


def test_message_segments_are_rendered_as_readable_text():
	message = [
		{'type': 'text', 'data': {'text': 'hello '}},
		{'type': 'at', 'data': {'name': 'Alice'}},
		{'type': 'text', 'data': {'text': ' '}},
		{'type': 'image', 'data': {'summary': 'cat.png'}},
	]
	assert message_to_text(message) == 'hello @Alice [图片:cat.png]'


def test_cq_string_is_decoded():
	assert message_to_text('hello &amp; [CQ:at,qq=42,name=Alice] [CQ:face,id=14]') == (
		'hello & @Alice [表情:14]'
	)


def test_chat_image_codes_are_converted_in_both_directions():
	segments = [
		{'type': 'image', 'data': {'url': 'https://example.invalid/cat.png', 'summary': 'cat'}},
	]
	assert message_to_text(segments, image_view=True) == (
		'[[CICode, url=https://example.invalid/cat.png, name=cat]]'
	)
	assert text_to_segments('before [[CICode, url=https://example.invalid/cat.png, name=cat]] after') == [
		{'type': 'text', 'data': {'text': 'before '}},
		{
			'type': 'image',
			'data': {'file': 'https://example.invalid/cat.png', 'summary': 'cat'},
		},
		{'type': 'text', 'data': {'text': ' after'}},
	]


def test_group_ids_accept_standard_and_nested_forms():
	assert group_ids({'group_id': 123}) == {123}
	assert group_ids({'group': {'group_id': '456'}}) == {456}


def test_split_text_prefers_newlines_and_limits_each_chunk():
	text = 'a' * 10 + '\n' + 'b' * 10 + '\n' + 'c' * 10
	assert split_text(text, 15) == ['a' * 10, 'b' * 10, 'c' * 10]
	assert split_text('abcdefghijk', 5) == ['abcde', 'fghij', 'k']
