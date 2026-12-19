from comfy_api.latest import ComfyExtension

from .relay import CanvasRelayVSRUpscale


class RelayExtension(ComfyExtension):
    async def get_node_list(self):
        return [CanvasRelayVSRUpscale]


async def comfy_entrypoint() -> RelayExtension:
    return RelayExtension()
