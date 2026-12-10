"""Long-term memory: short notes about the user, kept in notes.json between chats."""

import json
import pathlib

# Next to this file, so it's the same notes.json whichever folder you run from.
NOTES = pathlib.Path(__file__).parent / "notes.json"


def load_notes():
    """Return the saved notes, or [] if there are none yet."""
    if NOTES.exists():
        return json.loads(NOTES.read_text())
    return []


def save_notes(notes):
    """Write all the notes to notes.json as indented JSON."""
    NOTES.write_text(json.dumps(notes, indent=2))


def remember(note):
    """Save one note and say what was saved."""
    notes = load_notes()
    # One more than the biggest id so far, so ids stay unique even if a note is deleted.
    next_id = max((n["id"] for n in notes), default=0) + 1
    notes.append({"id": next_id, "note": note})
    save_notes(notes)
    return f"Saved note {next_id}: {note}"


def forget(note_id):
    """Delete the note with this id and say what happened."""
    notes = load_notes()
    kept = [n for n in notes if n["id"] != note_id]
    if len(kept) == len(notes):
        return f"There is no note {note_id}."
    save_notes(kept)
    return f"Deleted note {note_id}."


def as_text(notes):
    """The notes as lines like "[1] Vegetarian", for the system prompt."""
    if not notes:
        return "(no notes yet)"
    return "\n".join(f"[{n['id']}] {n['note']}" for n in notes)
