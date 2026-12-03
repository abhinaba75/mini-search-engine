# Ranking notes

BM25 combines inverse document frequency with a saturated term frequency.
Ranking a short note is different from ranking a long one, which is why b
normalizes for document length. The k1 parameter controls how quickly term
frequency saturates.

A quoted "exact phrase" is checked on token positions, not just a bag of words.
