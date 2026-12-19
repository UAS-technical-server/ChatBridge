import json
import socket
import struct

from chatbridge.core.network.cryptor import AESCryptor
from chatbridge.core.network.protocol import AbstractPacket

__all__ = [
	'send_data',
	'receive_data',
	'EmptyContent',
]

RECEIVE_BUFFER_SIZE = 1024
MAX_PACKET_SIZE = 1024 * 1024


class EmptyContent(socket.error):
	pass


def send_data(sock: socket.socket, cryptor: AESCryptor, packet: AbstractPacket):
	encrypted_data = cryptor.encrypt(json.dumps(packet.serialize(), ensure_ascii=False))
	if len(encrypted_data) > MAX_PACKET_SIZE:
		raise ValueError('Packet exceeds the maximum encrypted size')
	packet_data = struct.pack('I', len(encrypted_data)) + encrypted_data
	sock.sendall(packet_data)


def receive_data(sock: socket.socket, cryptor: AESCryptor, *, timeout: float, max_size: int = MAX_PACKET_SIZE) -> str:
	sock.settimeout(timeout)
	header = bytes()
	while len(header) < 4:
		chunk = sock.recv(4 - len(header))
		if not chunk:
			raise EmptyContent('Empty content received')
		header += chunk
	if len(header) < 4:
		raise EmptyContent('Empty content received')
	remaining_data_length = struct.unpack('I', header)[0]
	if remaining_data_length > max_size:
		raise ValueError('Packet length {} exceeds maximum {}'.format(remaining_data_length, max_size))
	encrypted_data = bytearray()
	while remaining_data_length > 0:
		buf = sock.recv(min(remaining_data_length, RECEIVE_BUFFER_SIZE))
		if not buf:
			raise EmptyContent('Connection closed during packet receive')
		encrypted_data += buf
		remaining_data_length -= len(buf)
	return cryptor.decrypt(bytes(encrypted_data))
