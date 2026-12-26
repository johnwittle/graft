# Graft TODO

## Completed ✓

- ~~Extract socketteer import to separate file~~ → `bin/graft-import`
- ~~Fix tool interleaving in imports~~ → proper assistant/user message splitting
- ~~Update /thinking to use 'adaptive'~~ → fixed in graft.py
- ~~Remove old convert_socketteer_format from graft.py~~ → replaced with subprocess call to `bin/graft-import`
- ~~Fix /compress~~ → removed instead (2026-12-26): single-pass whole-context summarizing isn't a comfortable way to manage memory

## Low Priority / Backlog

### Tests
`tests/` covers tool changes and transcript formatting. Further candidates:
- `bin/graft-import` (now the most complex piece)
- `Conversation.save()`/`load()` round-trips

### Type hints
Would help AI contributors and reduce type confusion bugs.

### Tool permission enforcement
`ToolExecutor.execute()` runs any tool by name regardless of `/shell` and `/tools` settings. Low priority since Claude respects the advertised tool list anyway (see "short programs" discussion in graft-manager transcript).

---

*Last updated: 2026-12-26*
