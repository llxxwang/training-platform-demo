# AI interaction coverage

The two identified Codex desktop sessions cover planning and implementation. See session-index.csv for the recorded model, UTC timestamps and associated commits. Tools used in these sessions include Codex chat, clock, JavaScript tool orchestration, shell commands, file patches, PDF extraction, Git and GitHub CLI during planning, and local Python and Node build, formatting and test tools. No separate AI autocomplete session is known to the implementation agent. Candidate to disclose any additional tools or non-exportable autocomplete.

The native JSONL files preserve chronological records including tool commands, edits, errors and returned outputs. The implementation prompt was a pasted attachment and is included separately as implementation-prompt.txt. Assessment.pdf is tracked at the root. Native output truncation, encrypted fields and unrecorded activity cannot be reconstructed. Account identifiers and masked credential text receive narrow replacements. The automatic scanner is a supplement to human review.

An empty ended_at marks a live snapshot. Rerun scripts/export_ai_evidence.sh after the final response. The index uses session metadata for start and the last recorded completed turn for end. Commit references run through the checkout at export time, excluding the subsequent packaging commit.

Candidate confirmation of independent completion is pending.
