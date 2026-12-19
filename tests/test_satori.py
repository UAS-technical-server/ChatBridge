from satori import At, Emoji, Image, Text

from chatbridge.impl.satori.entry import _elements_to_text


def test_satori_elements_are_rendered_as_readable_text():
	assert _elements_to_text([
		Text('hello '),
		At(id='42', name='Alice'),
		Text(' '),
		Emoji(id='14', name='微笑'),
		Text(' '),
		Image(src='https://example.invalid/cat.png', title='cat'),
	]) == 'hello @Alice [表情:微笑] [图片:cat]'
