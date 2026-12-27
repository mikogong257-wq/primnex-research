"""In-memory peer grants only. OS discovery removed."""
from dataclasses import dataclass
import time
ACTIONS=frozenset(("status","text_preview","place_preview","calendar_preview"))
TTL=1800


class Unavailable(Exception):
    pass


@dataclass(frozen=True,repr=False)
class Node:
    identity:str
    account:int
    address:str


@dataclass(frozen=True,repr=False)
class Network:
    local:Node
    peers:tuple[Node,...]
    offline:tuple[Node,...]=()

    def other(self,identity):
        matches=[p for p in self.peers if p.identity==identity]
        if len(matches)!=1:raise Unavailable("目标未在线或身份不唯一。")
        return matches[0]


class Access:
    """One in-memory device grant. Require fresh membership checks for every operation."""
    scopes=ACTIONS

    def __init__(self,network,identity,actions,*,confirmed,clock=time.monotonic):
        self.allowed=frozenset(actions)
        if confirmed is not True or not self.allowed or not self.allowed<=self.scopes:
            raise Unavailable("必须明确核对设备和允许的操作。")
        self.local=network.local
        self.peer=network.other(identity)
        self.clock=clock
        self.until=clock()+TTL
        self.revoked=False

    def revoke(self):
        self.revoked=True

    def authorize(self,read_network,remote_ip,action):
        if self.revoked or self.clock()>=self.until:
            self.revoke()
            raise Unavailable("授权已撤销或过期。")
        if remote_ip!=self.peer.address or action not in self.allowed:
            raise Unavailable("来源或操作未获授权。")
        try:
            current=read_network()
            if (not isinstance(current,Network) or self.revoked or self.clock()>=self.until or current.local!=self.local or
                    current.other(self.peer.identity)!=self.peer):
                raise Unavailable("连接已变化，需重新核对。")
        except Unavailable:
            self.revoke()
            raise
        except (OSError,subprocess.SubprocessError,ValueError,TypeError,RecursionError,OverflowError):
            self.revoke()
            raise Unavailable("未能确认专网状态。") from None
        return True


if __name__=="__main__":
    try:
        print("Eligible private peers:",len(local_status().peers))
    except Unavailable as e:print(str(e))
