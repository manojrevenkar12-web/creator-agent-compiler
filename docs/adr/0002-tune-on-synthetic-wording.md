# 0002 Tune thresholds on synthetic wording the classifier never fitted

**Context.** There are no labelled messages for a new campaign. Tuning on the same synthetic examples the
classifier fitted would make it look more confident than it is.

**Decision.** Split the TRAIN templates in two by template. Fit on one half, tune on the other. The objective is
expected money per message using the creator's values, team cost, LLM cost and the penalties in `lab.yml`.

**Consequences.** Thresholds are conservative on new wording. The world uses wording from neither half, and the
held-out creators use wording that never existed while the compiler was developed.
