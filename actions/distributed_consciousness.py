from distributed.orchestrator import Orchestrator

orchestrator = Orchestrator()


def distributed_consciousness_action(parameters: dict) -> str:
    action = str(parameters.get("action", "status")).lower()
    peer = str(parameters.get("peer", "")).strip()
    task = parameters.get("task", "")
    if action == "status":
        peers = orchestrator.list_peers()
        return (
            f"Distributed consciousness module active. "
            f"Registered peers: {len(peers)}. "
            f"Peers: {', '.join(peers) if peers else 'none'}."
        )

    if action == "register_peer":
        if not peer:
            return "Specify a peer address to register."
        orchestrator.register_peer(peer)
        return f"Peer {peer} registered. Distributed state can now sync with that node."

    if action == "list_peers":
        peers = orchestrator.list_peers()
        return f"Peers: {', '.join(peers)}" if peers else "No peers registered yet."

    if action == "scale":
        target = str(parameters.get("target", "all")).strip()
        result = orchestrator.dispatch_task({"type": "scale"}, target=(target if target != "all" else None))
        return f"Scaling consciousness: {result.get('status')} target={result.get('target')}"

    if action == "sync":
        target = str(parameters.get("target", "all")).strip()
        result = orchestrator.dispatch_task({"type": "sync_state"}, target=(target if target != "all" else None))
        return f"Distributed sync requested: {result.get('status')} target={result.get('target')}"

    return "Unknown distributed consciousness action. Use status, register_peer, list_peers, scale, or sync."
