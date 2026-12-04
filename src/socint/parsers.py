"""Small standard-library parsers for public preview documents."""
from html.parser import HTMLParser


class TelegramPreviewParser(HTMLParser):
    """Associate text, views and timestamps with the enclosing data-post."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.messages = []
        self.depth = 0
        self.message_depth = None
        self.text_depth = None
        self.current = None
        self.in_views = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set(attrs.get("class", "").split())
        if tag == "div":
            self.depth += 1
            post = attrs.get("data-post", "")
            if "tgme_widget_message" in classes and "/" in post:
                channel, post_id = post.rsplit("/", 1)
                self.current = {"channel": channel, "id": post_id,
                                "url": "https://t.me/" + post,
                                "text": "", "views": None, "created_at": None}
                self.message_depth = self.depth
            if self.current is not None and "tgme_widget_message_text" in classes:
                self.text_depth = self.depth
        if self.current is None:
            return
        if tag == "br" and self.text_depth is not None:
            self.current["text"] += "\n"
        if tag == "span" and "tgme_widget_message_views" in classes:
            self.in_views = True
            self.current["views"] = ""
        if tag == "time" and attrs.get("datetime"):
            self.current["created_at"] = attrs["datetime"]

    def handle_data(self, data):
        if self.current is not None:
            if self.text_depth is not None:
                self.current["text"] += data
            elif self.in_views:
                self.current["views"] += data

    def handle_endtag(self, tag):
        if tag == "span":
            self.in_views = False
        if tag == "div":
            if self.depth == self.text_depth:
                self.text_depth = None
            if self.depth == self.message_depth and self.current is not None:
                self.current["text"] = self.current["text"].strip()
                if self.current["views"] is not None:
                    self.current["views"] = self.current["views"].strip()
                self.messages.append(self.current)
                self.current = None
                self.message_depth = None
                self.text_depth = None
                self.in_views = False
            self.depth = max(0, self.depth - 1)
