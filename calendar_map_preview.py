"""Offline candidate only. A calendar preview can yield a map query, never an OS action."""
from dataclasses import dataclass
from hashlib import sha256

from remote_preview import Inbox, project, require


@dataclass(frozen=True, repr=False)
class PlaceReview:
    request: str
    place: str


class CalendarInbox(Inbox):
    """Two explicit local decisions. No message field can choose or launch an app."""

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self._place=None

    def revoke(self):
        with self.lock:
            self._place=None
            super().revoke()

    def discard_pending(self):
        with self.lock:
            self._place=None
            super().discard_pending()

    def receive(self,ip,pin,message):
        with self.lock:
            response=super().receive(ip,pin,message)
            # Switching the visible request retires the old map confirmation.
            # Receipt queries and replays of accepted requests keep it intact.
            if message["op"]=="preview" and response["state"]=="pending":
                self._place=None
            return response

    def _expire(self):
        super()._expire()
        if self._place is not None:
            record=self._records.get(self._place.request)
            if (record is None or self.wall()>=record.until
                    or self.grant.clock()>=record.deadline or self.grant.revoked):
                self._place=None

    def accept_summary(self,key,displayed,*,accept):
        """The caller shows the whole on-device summary before this local decision."""
        with self.lock:
            self._place=None
            require(self.inspect(key)==displayed)
            require(self._records[key].action=="calendar_preview")
            place=project("place_preview",displayed)
            require(project("calendar_preview",displayed)==displayed)
            if self.decide(key,displayed,accept=accept) is None:
                return None
            self._place=PlaceReview(key,place)
            return self._place

    def map_preview(self,review,displayed_place,current_summary,*,confirmed):
        """Produce a one-use local value for a simulated map search, no intent or URL."""
        with self.lock:
            require(review is not None and review is self._place)
            self._place=None
            if confirmed is False:
                return None
            require(confirmed is True and displayed_place==review.place)
            self._check(self.grant.peer.address,self.pin,"calendar_preview")
            record=self._records.get(review.request)
            require(record is not None and record.state=="accepted" and
                    record.action=="calendar_preview" and self.wall()<record.until and
                    self.grant.clock()<record.deadline and not self.grant.revoked)
            require(isinstance(current_summary,str) and
                    project("calendar_preview",current_summary)==current_summary and
                    sha256(current_summary.encode("utf8")).digest()==record.digest and
                    project("place_preview",current_summary)==review.place)
            return {"query":review.place}
