# Verification and review scope

Run the commands in the README to check strict parsing, exact accounting and installed console/module behavior. The original bakery example is independently worked in MODEL.md; tests cover weighted outcomes, conservation identities, zero demand, ties, near-decimal values, input limits and invalid data.

A domain manager implemented strict input validation and supervised a separate worker implementing the pure numerical model. The lead integrated CLI/file handling, reports, packaging and documentation, then exercised the installed normal entry point and independent checks. Final changes are cross-checked through the actual authenticated Claude CLI before publication. Claude's role is static review; it does not substitute for executed tests, installed-package verification or source validation. Detailed tool responses, test logs and source hashes are retained in the local release receipt rather than invented as GitHub review approvals.

CI tests Python 3.11 and 3.13 on Linux and checks an installed package outside its source import path. Local macOS verification is separate. Runtime dependencies are limited to the Python standard library. Windows and filesystems without hard-link support are not validated targets for the output-publication protocol.

Exact arithmetic establishes the conditional accounting and ranking for the supplied data. It does not establish that weights are true probabilities, factors are empirically accurate, source declarations are authentic or results are useful predictions. The first example is wholly hypothetical.
