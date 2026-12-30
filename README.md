# splent_feature_attendance

Who was at something: a meeting, a talk, a lab.

A thing that offers `attendance` gets the list in its page. Whoever may edit it ticks the people it expects, adds others by the address of their account, or opens a sheet that each one signs with a link or its QR code. Closing the sheet ends the link.

```python
register_target("meeting", ..., offers={"attendance": {"people": lambda m: ids}})
```

`"own": False` in those terms keeps whoever edits the thing from noting their own.

Any feature asks who was there without knowing this one:

```python
from splent_framework.people import people_pairs

people_pairs("attended", "meeting")           # {(user id, meeting id), ...}
people_pairs("attended", "meeting", user.id)
```
