# Baseline Results

HDFS remains strong under chronological validation: the best supervised chronological result is random_forest with template_tfidf features, F1 = 0.9996. BGL is more sensitive to temporal splitting: the best random-split result is linear_svm with event_counts features, F1 = 0.9496, whereas the best chronological result drops to F1 = 0.6563.

These results should be interpreted as edge-detection baselines only. Linear SVM convergence warnings and BGL parser fragmentation are documented in the validation artifacts and should be reported as limitations rather than hidden.
