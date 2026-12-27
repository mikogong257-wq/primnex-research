"""Deliberate, literal field selection for the desktop wireless relay."""
from datetime import datetime
import re
from unicodedata import normalize

MODES=("全文","仅地点","日程摘要")
_FIELDS={"主题":"title","标题":"title","事项":"title","时间":"when","地址":"place","地点":"place"}
_SKIP={"备注","电话","联系人","会议号"}
_CHANGE=re.compile(
    r"改期|改签|取消|作废|延期|改[在为到去至成]|[移挪迁转换][到至去]|换成|"
    r"不在|不去|别去|不要去|不再[去在]|推迟|延后|待定|另行|更改|更换|备选|"
    r"原址|旧址|新址|改址|改往|搬到|调整|更正|变更|暂缓|提前|另定")
# Match after NFKC and removal of field separators. Do not treat meeting
# credentials as a room number, even if they contain fewer than six digits.
MEETING_ACCESS=re.compile(
    r"暗号|(?:入会|参会|入场|通行|接入|会议室?)(?:码|号|编号|代码|凭证|密钥|口令|密码|ID|PIN|链接)|"
    r"meeting(?:id|number|code|pin)|accesscode|joincode",re.I)
_ROOM_RISK=re.compile(
    r"[0-9]{4}|线上|在线|视频|远程|网络|虚拟|腾讯|飞书|钉钉|zoom|teams|"
    r"账号|凭证|二维码|房间号|房号|ID[0-9]|另有|入会|邀请码|暗语|密令|改|搬到|不在",re.I)
# A human-readable line can contain a location followed by private instructions
# or a second time. Never copy such a line into a structured map/calendar field.
_PLACE_DETAILS=re.compile(
    r"暗号|收件人|携带|记得带|退票|车票|取票|乘车人|席位|座位|晚点|停运|"
    r"今天|明天|后天|(?:星期|周)[一二三四五六日天]|"
    r"(?:凌晨|早上|上午|中午|下午|晚上)[0-9零〇一二两三四五六七八九十]|"
    r"[0-9零〇一二两三四五六七八九十]点(?:钟|半|一刻|三刻|[0-9]|在|去|到|开会)")
_PRIVATE=re.compile(r"\d{6}|证件|口令|密码|会议号|验证码|门禁|门码|号码|地址|附件|邮箱|电话|手机|微信|邀请|链接|身份证|取件|提取|转发|订单|账号|银行|车次|车厢|检票|付款|备注|联系|请|分享|传给|提醒|或|时间|备用|pass(?:word|code)?|pin|otp|secret|token|code|email",re.I)


def compact(text):
    return re.sub(r"[ ()·-]","",text)


def safe(value):
    folded=compact(value)
    return (bool(re.fullmatch(r"[\u3400-\u9fffA-Za-z0-9 ()·-]{1,60}",value))
            and re.search(r"[\u3400-\u9fffA-Za-z]",value) is not None
            and not _PRIVATE.search(folded) and not MEETING_ACCESS.search(folded))


def ordinary_room(place,folded):
    if "会议" not in folded:return True
    return (place.endswith("会议室") and folded.count("会议")==1
            and re.fullmatch(r"[\u3400-\u9fffA-Za-z0-9]{1,32}会议室",folded) is not None
            and not _ROOM_RISK.search(folded))


def extract(text,mode,now=None):
    if mode=="全文":return text
    if mode not in MODES or not text or len(text)>2400:return None
    normal=normalize("NFKC",text)
    if _CHANGE.search(compact(normal)):return None
    fields={}
    for line in normal.split("\n"):
        if not line.strip():continue
        key,sep,value=line.partition(":")
        key,value=key.strip(),value.strip()
        if not sep or not value or re.search("地址|地点|集合点|会场",compact(value)):return None
        if key in _SKIP:
            if mode=="日程摘要" and key=="备注" and re.search(r"今天|明天|后天|周[一二三四五六日天]|[0-9]:|[点时]",value):
                return None
            continue
        field=_FIELDS.get(key)
        if not field or field in fields:return None
        fields[field]=value
    place=fields.get("place","")
    folded=compact(place)
    if not safe(place) or _PLACE_DETAILS.search(folded) or not ordinary_room(place,folded):return None
    if mode=="仅地点":return place
    title,when=fields.get("title",""),fields.get("when","")
    if not safe(title) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}",when):
        return None
    try:
        if datetime.strptime(when,"%Y-%m-%d %H:%M") <= (now or datetime.now()):return None
    except ValueError:return None
    return f"主题：{title}\n时间：{when}\n地点：{place}"
