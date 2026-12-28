import re

def requested(text):
    return bool(re.search(r"\b(?:(?:can you |could you )?(?:view|analyze|describe|capture|scan|read|see|look at|look on|watch|inspect|check|explain|show|share) (?:what(?:'s| is) on )?(?:my |the |this )?(?:current )?(?:screen|display|desktop|monitor|window)|take a screenshot|(?:on|at) (?:my |the |this )?(?:screen|display|desktop)|(?:see|look at|read|check|explain|inspect|share|show) (?:my |the |this )?(?:screen|display|window|error|dialog|desktop)|where (?:do|should) I click|what am I looking at|what (?:do|can) you see|what is this error)\b",text,re.I))

