# FIFO task assignment by release time

[简体中文](../../../docs_zh/algorithms/assignment/fifo.md)

Category `assignment`, selection ID `fifo`.

[Algorithm index](../README.md) · [Shared protocols and parameters](../common.md)

See the [FIFO implementation](../../../algorithms/assignment/standard.py) and the [read-only contracts](../../../framework/backend/contracts.py) for task states and vehicle eligibility.

## Selection rules

Each `assign()` call selects eligible vehicles and pending tasks from the current snapshot.

1. Sort eligible vehicles by ascending vehicle ID.
2. Sort pending tasks by ascending `(release_tick, task_id)`.
3. Pair the two sequences in order and return `AssignmentUpdates`, producing as many pairs as the shorter sequence allows.

A vehicle is eligible when it has no current task and its state is PARKED, IDLE, or RETURNING. An idle vehicle returning to a depot can accept a new task. Vehicles already assigned a task keep that assignment.

For eligible vehicles `[V1, V4]` and sorted tasks `[T2, T5, T8]`, the proposal is `V1 → T2` and `V4 → T5`. T8 stays pending.

## State and parameters

FIFO computes matches from each snapshot and has no cross-tick decision cache or configurable parameters. The kernel records the final task association and timestamps after validating the proposal.

## Scope

FIFO is a deterministic assignment baseline. It ignores pickup distance, drop-off locations, congestion, and dispatch queues, so it offers no guarantee of minimum travel distance.

Tied release ticks are ordered by task ID. Vehicles are also sorted by ID, so identical snapshots produce the same output order.
