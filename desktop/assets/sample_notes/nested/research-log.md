# Research log

Folder health is a feature. The reader checks UTF-32 and UTF-16 byte order marks
before NUL bytes, because a UTF-16 note contains NUL bytes in plain ASCII.

The index is one SQLite file. Deleting it rebuilds the index and never touches
the notes.
