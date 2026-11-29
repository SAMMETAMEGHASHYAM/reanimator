# Reanimator

Reanimator translates a defined subset of COBOL into readable Python, then proves equivalence by running both implementations against thousands of generated inputs using GnuCOBOL (`cobc`) as the reference. The result is either a certificate of zero mismatches or a minimal counterexample.
