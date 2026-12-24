# ArkSD - Volcengine Ark Seedance 2.x video generation nodes for ComfyUI.

import logging

LOGGER = logging.getLogger("arksd")

WEB_DIRECTORY = "./web"

NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}

try:
    import httpx  # noqa: F401
except ImportError:  # pragma: no cover - only hit on a broken install
    LOGGER.error(
        "[ArkSD] the 'httpx' package is missing. Install the dependencies with "
        "'pip install -r custom_nodes/comfyui-arksd/requirements.txt' and restart ComfyUI."
    )
    raise

try:
    from .nodes.nodes_asset import ArkSDAsset, ArkSDAssetManual

    NODE_CLASS_MAPPINGS["ArkSD_Asset"] = ArkSDAsset
    NODE_DISPLAY_NAME_MAPPINGS["ArkSD_Asset"] = "ArkSD Asset"
    NODE_CLASS_MAPPINGS["ArkSD_AssetManual"] = ArkSDAssetManual
    NODE_DISPLAY_NAME_MAPPINGS["ArkSD_AssetManual"] = "ArkSD Asset (Manual ID)"
except ImportError as exc:  # pragma: no cover - only hit outside ComfyUI
    LOGGER.debug("[ArkSD] asset node not registered: %s", exc)

try:
    from .nodes.nodes_video import (
        ArkSDSeedance20,
        ArkSDSeedance20Fast,
        ArkSDSeedance20Mini,
        ArkSDSeedance25,
        ArkSDSeedance25Flash,
        ArkSDSeedance25Frames,
        ArkSDSeedance26,
        ArkSDSeedance26Frames,
        ArkSDSeedance26Flash,
    )

    NODE_CLASS_MAPPINGS.update(
        {
            "ArkSD_Seedance25": ArkSDSeedance25,
            "ArkSD_Seedance25Flash": ArkSDSeedance25Flash,
            "ArkSD_Seedance25Frames": ArkSDSeedance25Frames,
            "ArkSD_Seedance26": ArkSDSeedance26,
            "ArkSD_Seedance26Frames": ArkSDSeedance26Frames,
            "ArkSD_Seedance26Flash": ArkSDSeedance26Flash,
            "ArkSD_Seedance20": ArkSDSeedance20,
            "ArkSD_Seedance20Fast": ArkSDSeedance20Fast,
            "ArkSD_Seedance20Mini": ArkSDSeedance20Mini,
        }
    )
    NODE_DISPLAY_NAME_MAPPINGS.update(
        {
            "ArkSD_Seedance25": "ArkSD Seedance 2.5",
            "ArkSD_Seedance25Flash": "ArkSD Seedance 2.5 Flash",
            "ArkSD_Seedance25Frames": "ArkSD Seedance 2.5 Frames",
            "ArkSD_Seedance26": "ArkSD Seedance 2.6",
            "ArkSD_Seedance26Frames": "ArkSD Seedance 2.6 Frames",
            "ArkSD_Seedance26Flash": "ArkSD Seedance 2.6 Flash",
            "ArkSD_Seedance20": "ArkSD Seedance 2.0",
            "ArkSD_Seedance20Fast": "ArkSD Seedance 2.0 Fast",
            "ArkSD_Seedance20Mini": "ArkSD Seedance 2.0 Mini",
        }
    )
except ImportError as exc:  # pragma: no cover - only hit outside ComfyUI
    LOGGER.debug("[ArkSD] generation nodes not registered: %s", exc)

try:
    from .nodes.nodes_draft import ArkSDDraftToVideo
    from .nodes.nodes_task import ArkSDQueryTask, ArkSDTaskList

    NODE_CLASS_MAPPINGS.update(
        {
            "ArkSD_DraftToVideo": ArkSDDraftToVideo,
            "ArkSD_QueryTask": ArkSDQueryTask,
            "ArkSD_TaskList": ArkSDTaskList,
        }
    )
    NODE_DISPLAY_NAME_MAPPINGS.update(
        {
            "ArkSD_DraftToVideo": "ArkSD Draft to Video",
            "ArkSD_QueryTask": "ArkSD Query Task",
            "ArkSD_TaskList": "ArkSD Task List",
        }
    )
except ImportError as exc:  # pragma: no cover - only hit outside ComfyUI
    LOGGER.debug("[ArkSD] task nodes not registered: %s", exc)

try:
    from .nodes.nodes_last_frame import ArkSDLastFrame

    NODE_CLASS_MAPPINGS["ArkSD_LastFrame"] = ArkSDLastFrame
    NODE_DISPLAY_NAME_MAPPINGS["ArkSD_LastFrame"] = "ArkSD Last Frame"
except ImportError as exc:  # pragma: no cover - only hit outside ComfyUI
    LOGGER.debug("[ArkSD] last frame node not registered: %s", exc)

try:
    from .nodes.video_save import ArkSD_SaveVideo

    NODE_CLASS_MAPPINGS["ArkSD_SaveVideo"] = ArkSD_SaveVideo
    NODE_DISPLAY_NAME_MAPPINGS["ArkSD_SaveVideo"] = "ArkSD Save Video"
except ImportError as exc:  # pragma: no cover - only hit outside ComfyUI
    LOGGER.debug("[ArkSD] save video node not registered: %s", exc)

try:
    from .nodes.nodes_llm import ArkSDLLM, ArkSDTexts

    NODE_CLASS_MAPPINGS.update(
        {
            "ArkSD_LLM": ArkSDLLM,
            "ArkSD_Texts": ArkSDTexts,
        }
    )
    NODE_DISPLAY_NAME_MAPPINGS.update(
        {
            "ArkSD_LLM": "ArkSD LLM",
            "ArkSD_Texts": "ArkSD Texts",
        }
    )
except ImportError as exc:  # pragma: no cover - only hit outside ComfyUI
    LOGGER.debug("[ArkSD] LLM nodes not registered: %s", exc)

try:
    from .nodes.nodes_paint import ArkSDPaintImage

    NODE_CLASS_MAPPINGS["ArkSD_Paint"] = ArkSDPaintImage
    NODE_DISPLAY_NAME_MAPPINGS["ArkSD_Paint"] = "ArkSD Paint"
except ImportError as exc:  # pragma: no cover - only hit outside ComfyUI
    LOGGER.debug("[ArkSD] paint node not registered: %s", exc)

try:
    from .nodes.nodes_audio import ArkSD_Audio, ArkSD_AudioSeparate, ArkSD_AudioDub
    from .nodes.audio_save import ArkSD_SaveAudio, ArkSD_SaveSubtitle

    NODE_CLASS_MAPPINGS.update(
        {
            "ArkSD_Audio": ArkSD_Audio,
            "ArkSD_AudioSeparate": ArkSD_AudioSeparate,
            "ArkSD_AudioDub": ArkSD_AudioDub,
            "ArkSD_SaveAudio": ArkSD_SaveAudio,
            "ArkSD_SaveSubtitle": ArkSD_SaveSubtitle,
        }
    )
    NODE_DISPLAY_NAME_MAPPINGS.update(
        {
            "ArkSD_Audio": "ArkSD Audio",
            "ArkSD_AudioSeparate": "ArkSD Audio Separate",
            "ArkSD_AudioDub": "ArkSD Audio Dub",
            "ArkSD_SaveAudio": "ArkSD Save Audio",
            "ArkSD_SaveSubtitle": "ArkSD Save Subtitle",
        }
    )
except ImportError as exc:  # pragma: no cover - only hit outside ComfyUI
    LOGGER.debug("[ArkSD] audio nodes not registered: %s", exc)

try:
    from .nodes.nodes_load import ArkSDLoadAudio, ArkSDLoadImage, ArkSDLoadVideo

    NODE_CLASS_MAPPINGS.update(
        {
            "ArkSD_LoadImage": ArkSDLoadImage,
            "ArkSD_LoadAudio": ArkSDLoadAudio,
            "ArkSD_LoadVideo": ArkSDLoadVideo,
        }
    )
    NODE_DISPLAY_NAME_MAPPINGS.update(
        {
            "ArkSD_LoadImage": "ArkSD Load Image",
            "ArkSD_LoadAudio": "ArkSD Load Audio",
            "ArkSD_LoadVideo": "ArkSD Load Video",
        }
    )
except ImportError as exc:  # pragma: no cover - only hit outside ComfyUI
    LOGGER.debug("[ArkSD] load nodes not registered: %s", exc)

try:
    from .nodes.routes import register_routes

    register_routes()
except (ImportError, AttributeError) as exc:  # pragma: no cover - only outside ComfyUI
    LOGGER.debug("[ArkSD] HTTP routes not registered: %s", exc)

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS", "WEB_DIRECTORY"]
