"""Reply outcomes shared by transcript recording and analytics.

Values match the CHECK constraint on public.chat_messages.status.
"""

COMPLETE = "complete"  # the stream ended with "done"
NO_ANSWER = "no_answer"  # nothing relevant found, the model was never called
ERROR = "error"  # an "error" event, or the route failed before streaming
CANCELLED = "cancelled"  # the client left before "done" or "error"
