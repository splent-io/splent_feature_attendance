from splent_framework.db import db


class AtTalk(db.Model):
    """Something of another feature people go to."""

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(50))
    owner_id = db.Column(db.Integer)
    over = db.Column(db.Boolean, default=False)
