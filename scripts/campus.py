import functools
import ipaddress
import struct
import secrets
import socket


@functools.lru_cache(None)
def resolve(host, index, server):
    if not host.endswith(".hhu.edu.cn"):
        raise ValueError("非学校域名")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.IPPROTO_IP, 31, index.to_bytes(4, "big"))
        s.settimeout(3)
        s.connect((str(ipaddress.IPv4Address(server)), 53))
        q = (
            struct.pack("!6H", secrets.randbits(16), 256, 1, 0, 0, 0)
            + b"".join(bytes([len(p)]) + p.encode() for p in host.split("."))
            + b"\0\0\1\0\1"
        )
        s.send(q)
        a = s.recv(2048)
        if (
            a[:2] != q[:2]
            or a[12 : len(q)] != q[12:]
            or a[len(q) : len(q) + 6] != b"\xc0\x0c\x00\x01\x00\x01"
            or a[len(q) + 10 : len(q) + 12] != b"\x00\x04"
        ):
            raise OSError("校园网 DNS 未返回直接的 A 记录 " + host)
        ip = ipaddress.ip_address(a[len(q) + 12 : len(q) + 16])
        if ip not in ipaddress.ip_network("10.0.0.0/8") and not ip.is_global:
            raise OSError("非校园网地址")
        return str(ip)


def rules(index, server):
    return "--host-resolver-rules=" + ", ".join(
        "MAP " + h + " " + resolve(h, index, server)
        for h in [
            "zhjs161.hhu.edu.cn",
            "zhjs163.hhu.edu.cn",
            "authserver.hhu.edu.cn",
            "jxzx.hhu.edu.cn",
        ]
    )
