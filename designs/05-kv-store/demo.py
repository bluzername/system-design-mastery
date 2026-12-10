"""Run the key-value store: route, replicate, then break it on purpose and check every answer."""

from __future__ import annotations

from chaos import run_chaos
from kv_store import KVStore
from linearizability import Op, failing_keys, shrink
from raft import safety_violations

SEEDS = 50  # chaos runs per experiment; each seed is a different, replayable disaster
SHARDS, REPLICAS = 3, 3
FAULT_CHANCE = 0.05  # chance, every 10 ms, that a crash, restart, partition or heal happens


def ask(store: KVStore, kind: str, key: str, text: str | None = None) -> str | None:
    """One client operation, waited for. Returns what a read saw."""
    request = store.start(0, kind, key, text)
    while request in store.pending:
        store.tick()
    return store.history[-1].value


def experiment(local_reads: bool, dedupe: bool) -> tuple[dict[str, int], list[Op] | None]:
    """Every seed under chaos; totals, and the shortest failing history of the first failure."""
    totals = dict.fromkeys(("runs failed", "operations", "gave up", "crashes", "partitions",
                            "retries", "duplicates", "raft violations"), 0)
    proof = None
    for seed in range(SEEDS):
        report = run_chaos(seed, local_reads, dedupe, SHARDS, REPLICAS,
                           fault_chance=FAULT_CHANCE)
        store = report.store
        bad = failing_keys(store.history)
        totals["runs failed"] += bool(bad)
        totals["operations"] += len(store.history)
        totals["gave up"] += sum(op.returned is None for op in store.history)
        totals["crashes"] += report.crashes
        totals["partitions"] += report.partitions
        totals["retries"] += store.retries
        # Copies of one request that reached the log twice, dropped by one replica per shard
        # (every replica drops the same ones: they apply the same log).
        totals["duplicates"] += sum(group[0].sessions.replays for group in store.replicas.values())
        totals["raft violations"] += sum(safety_violations(g) for g in store.groups.values())
        if bad:  # keep the shortest proof found across every failing run
            found = shrink([op for op in store.history if op.key == bad[0]])
            proof = found if proof is None or len(found) < len(proof) else proof
    return totals, proof


def show(totals: dict[str, int], proof: list[Op] | None) -> None:
    print(f"      operations {totals['operations']:,}, client gave up on {totals['gave up']}, "
          f"crashes {totals['crashes']}, partitions {totals['partitions']}")
    print(f"      retries sent {totals['retries']:,}, duplicate copies dropped "
          f"{totals['duplicates']}, Raft safety violations {totals['raft violations']}")
    passed = SEEDS - totals["runs failed"]
    print(f"      checker: {passed} of {SEEDS} runs linearizable")
    if proof is None:
        return
    print(f"      shortest history no single order explains ({len(proof)} operations):")
    # Event numbers are global and large; renumber them 1, 2, 3... so the overlaps read easily.
    moments = sorted({op.invoked for op in proof} | {op.returned for op in proof if op.returned})
    rank = {moment: number for number, moment in enumerate(moments, start=1)}
    for op in sorted(proof, key=lambda op: op.invoked):
        what = f"get {op.key} -> {op.value!r}" if op.kind == "get" else \
            f"{op.kind} {op.key} {op.value!r}"
        end = rank[op.returned] if op.returned else "never"
        print(f"        client {op.client}  {what:<26} invoked {rank[op.invoked]}, answered {end}")


def main() -> None:
    print(f"SIMULATION: a key-value store of {SHARDS} shards x {REPLICAS} replicas, "
          "built from chapters 03, 13 and 18\n")

    store = KVStore(SHARDS, REPLICAS, seed=0)
    print("[1/4] No faults. Each key lives on one shard; each shard is a Raft group.")
    for key in ("k0", "k1", "k2", "k3"):
        print(f"      {key} -> {store.ring.node_for(key)}")
    ask(store, "set", "k0", "a,")
    ask(store, "append", "k0", "b,")
    print(f"      set k0 'a,', append k0 'b,', get k0 -> {ask(store, 'get', 'k0')!r}")
    shard = store.ring.node_for("k0")
    copies = [replica.data.get("k0") for replica in store.replicas[shard]]
    print(f"      the {len(copies)} replicas of {shard} hold: {copies}\n")

    print(f"[2/4] Faults: {SEEDS} seeded runs of 3 seconds each, then a calm stretch.")
    totals, proof = experiment(local_reads=False, dedupe=True)
    show(totals, proof)
    safe = SEEDS - totals["runs failed"]

    print("\n[3/4] Bug 1: a leader answers reads from its own copy (local_reads=True).")
    stale, proof = experiment(local_reads=True, dedupe=True)
    show(stale, proof)

    print("\n[4/4] Bug 2: replicas don't drop duplicate requests (dedupe=False).")
    twice, proof = experiment(local_reads=False, dedupe=False)
    show(twice, proof)

    print(f"\nRESULT: the store passed the checker on {safe} of {SEEDS} seeded runs. Reads "
          f"from a leader's own copy\n        failed {stale['runs failed']}; skipping dedupe "
          f"failed {twice['runs failed']}. The checker knows nothing about Raft:\n        it "
          "only asks whether one plain dict could have given every answer the clients saw.")


if __name__ == "__main__":
    main()
