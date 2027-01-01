"""Grounded question answering over Ghana's 1992 Constitution (DCIT 313, Team G).

Systems:
  S1  BM25 keyword search (baseline)
  S2  dense retrieval + local LLM drafting a cited answer, no checking
  S3  S2 + three verification gates (Section 6.1 of the M2 proposal)
"""
