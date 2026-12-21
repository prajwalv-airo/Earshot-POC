"""SV-06 Clustering. FR-033, FR-034, BR-012.

Group findings of one failure type that share a rep, queue or product within
CLUSTER_WINDOW days. Reaching exactly CLUSTER_MIN forms a cluster.

Not built yet. Decide first what happens when one finding fits a rep, a queue and a product
group at once: the BRD does not say. See docs/open-questions.md, question 7.
"""
