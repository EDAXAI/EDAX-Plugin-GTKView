"""PCBX waveform export through the public EDAX PCB Python SDK."""

from edax.pcb import connect


def export(request: dict, output_path: str) -> str:
    parameters = request["parameters"]
    history_index = int(parameters.get("history_index", -1))
    with connect(
        parameters.get("ipc_host", "127.0.0.1"),
        int(parameters["ipc_port"]),
    ) as application:
        exported = application.schematic.export_vcd(
            output_path,
            history_index=history_index,
        )
    return str(exported["path"])
