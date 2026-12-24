import pytest
from comfy_api.latest import io
from nodes import nodes_video
from nodes.constants import MODELS


def test_build_body_minimal():
    body = nodes_video.build_body(MODELS["seedance_2_0"], {
        "prompt": "a cat", "resolution": "720p", "ratio": "adaptive",
        "duration": 5, "seed": -1, "watermark": False, "generate_audio": True,
        "images": [], "videos": [], "audios": [],
    })
    assert body["model"] == "doubao-seedance-2-0-260128"
    assert body["resolution"] == "720p"
    assert body["duration"] == 5
    assert "output_format" not in body
    assert "draft" not in body


def test_build_body_25_only_params():
    body = nodes_video.build_body(MODELS["seedance_2_5"], {
        "prompt": "a cat", "resolution": "720p", "ratio": "adaptive",
        "duration": 5, "seed": -1, "watermark": False, "generate_audio": True,
        "images": ["https://example.com/cat.png"], "videos": [], "audios": [],
        "output_format": "mov", "draft": True, "omni_reference_task_type": "reference",
        "priority": 3,
    })
    assert body["output_format"] == "mov"
    assert body["draft"] is True
    assert body["omni_reference_task_type"] == "reference"
    assert body["priority"] == 3


def test_build_body_omits_task_type_for_text_to_video():
    body = nodes_video.build_body(MODELS["seedance_2_5"], {
        "prompt": "a cat", "resolution": "720p", "ratio": "adaptive",
        "duration": 5, "seed": -1, "watermark": False, "generate_audio": True,
        "images": [], "videos": [], "audios": [],
        "omni_reference_task_type": "reference",
    })
    assert "omni_reference_task_type" not in body


def test_build_body_omits_task_type_for_auto():
    body = nodes_video.build_body(MODELS["seedance_2_5"], {
        "prompt": "a cat", "resolution": "720p", "ratio": "adaptive",
        "duration": 5, "seed": -1, "watermark": False, "generate_audio": True,
        "images": ["https://example.com/cat.png"], "videos": [], "audios": [],
        "omni_reference_task_type": "auto",
    })
    assert "omni_reference_task_type" not in body


def test_build_body_draft_forces_480p():
    body = nodes_video.build_body(MODELS["seedance_2_5"], {
        "prompt": "a cat", "resolution": "1080p", "ratio": "adaptive",
        "duration": 5, "seed": -1, "watermark": False, "generate_audio": True,
        "images": [], "videos": [], "audios": [], "draft": True,
    })
    assert body["resolution"] == "480p"


def test_collect_references_orders_by_index():
    images = {"reference_image_0": "a", "reference_image_2": "c", "reference_image_1": "b"}
    imgs, vids, auds = nodes_video.collect_references(images, {}, {})
    assert imgs == ["a", "b", "c"]


def test_collect_references_skips_none():
    images = {"reference_image_0": "a", "reference_image_1": None}
    imgs, _, _ = nodes_video.collect_references(images, {}, {})
    assert imgs == ["a"]


def test_reference_slot_types_are_multitype():
    schema = nodes_video.ArkSDSeedance25.define_schema()
    by_id = {i.id: i for i in schema.inputs}
    image_template = by_id["reference_images"].template.input
    assert isinstance(image_template, io.MultiType.Input)
    assert "IMAGE" in image_template.get_io_type()
    assert "STRING" in image_template.get_io_type()
    video_template = by_id["reference_videos"].template.input
    assert isinstance(video_template, io.MultiType.Input)
    assert "VIDEO" in video_template.get_io_type()
    assert "STRING" in video_template.get_io_type()
    audio_template = by_id["reference_audios"].template.input
    assert isinstance(audio_template, io.MultiType.Input)
    assert "AUDIO" in audio_template.get_io_type()
    assert "STRING" in audio_template.get_io_type()


def test_autogrow_maxima_match_model():
    schema = nodes_video.ArkSDSeedance25.define_schema()
    by_id = {i.id: i for i in schema.inputs}
    assert by_id["reference_images"].template.max == 30
    assert by_id["reference_videos"].template.max == 10
    assert by_id["reference_audios"].template.max == 10
    schema20 = nodes_video.ArkSDSeedance20.define_schema()
    by_id20 = {i.id: i for i in schema20.inputs}
    assert by_id20["reference_images"].template.max == 9
    assert by_id20["reference_videos"].template.max == 3
    assert by_id20["reference_audios"].template.max == 3


# ------------------------------------------------------------- defaults


def _input_defaults(node_cls):
    return {i.id: getattr(i, "default", None) for i in node_cls.define_schema().inputs}


def test_all_generation_nodes_default_duration_to_5():
    for node_cls in (
        nodes_video.ArkSDSeedance25,
        nodes_video.ArkSDSeedance25Flash,
        nodes_video.ArkSDSeedance20,
        nodes_video.ArkSDSeedance20Fast,
        nodes_video.ArkSDSeedance20Mini,
    ):
        assert _input_defaults(node_cls)["duration"] == 5, node_cls.__name__


def test_seedance_25_defaults_to_draft():
    assert _input_defaults(nodes_video.ArkSDSeedance25)["draft"] is True


def test_seedance_25_spec():
    spec = MODELS["seedance_2_5"]
    assert spec.model_id == "doubao-seedance-2-5-260628"
    assert spec.resolutions == ["480p", "720p", "1080p", "4k"]
    assert spec.default_resolution == "720p"
    assert (spec.duration_min, spec.duration_max, spec.duration_default) == (4, 30, 5)
    assert (spec.max_images, spec.max_videos, spec.max_audios) == (30, 10, 10)
    assert spec.supports_output_format is True
    assert spec.supports_draft is True
    assert spec.supports_task_type is True


def test_seedance_25_node_offers_4k():
    schema = nodes_video.ArkSDSeedance25.define_schema()
    by_id = {i.id: i for i in schema.inputs}
    assert by_id["resolution"].options == ["480p", "720p", "1080p", "4k"]


def test_other_models_have_no_draft_input():
    for node_cls in (
        nodes_video.ArkSDSeedance20,
        nodes_video.ArkSDSeedance20Fast,
        nodes_video.ArkSDSeedance20Mini,
    ):
        assert "draft" not in _input_defaults(node_cls)


def test_seedance_25_flash_spec():
    spec = MODELS["seedance_2_5_flash"]
    assert spec.model_id == "doubao-seedance-2-5-flash-261115"
    assert spec.resolutions == ["480p", "720p"]
    assert spec.default_resolution == "480p"
    assert (spec.duration_min, spec.duration_max, spec.duration_default) == (4, 30, 5)
    assert (spec.max_images, spec.max_videos, spec.max_audios) == (10, 5, 5)
    assert spec.supports_output_format is True
    assert spec.supports_draft is False
    assert spec.supports_task_type is False


def test_seedance_25_flash_node_schema():
    schema = nodes_video.ArkSDSeedance25Flash.define_schema()
    by_id = {i.id: i for i in schema.inputs}
    assert by_id["resolution"].options == ["480p", "720p"]
    assert by_id["reference_images"].template.max == 10
    assert by_id["reference_videos"].template.max == 5
    assert by_id["reference_audios"].template.max == 5
    assert by_id["output_format"].default == "mp4"
    assert "draft" not in by_id
    assert "omni_reference_task_type" not in by_id


def test_seedance_25_flash_body_omits_unsupported_params():
    body = nodes_video.build_body(MODELS["seedance_2_5_flash"], {
        "prompt": "a cat", "resolution": "720p", "ratio": "adaptive",
        "duration": 5, "seed": -1, "watermark": False, "generate_audio": True,
        "images": [], "videos": [], "audios": [],
        "draft": True, "omni_reference_task_type": "reference",
    })
    assert body["model"] == "doubao-seedance-2-5-flash-261115"
    assert body["resolution"] == "720p"
    assert "draft" not in body
    assert "omni_reference_task_type" not in body


def test_submit_and_collect_exists():
    assert callable(nodes_video._submit_and_collect)


def _frames_params(**overrides):
    params = {
        "prompt": "a cat", "resolution": "720p", "duration": 5, "seed": -1,
        "watermark": False, "generate_audio": True,
        "first_frame": None, "last_frame": None,
    }
    params.update(overrides)
    return params


def test_build_frames_body_text_only():
    body = nodes_video.build_frames_body(MODELS["seedance_2_5"], _frames_params())
    assert body["content"] == [{"type": "text", "text": "a cat"}]
    assert "omni_reference_task_type" not in body


def test_build_frames_body_first_frame_only():
    body = nodes_video.build_frames_body(
        MODELS["seedance_2_5"], _frames_params(first_frame="https://example.com/a.png")
    )
    images = [item for item in body["content"] if item["type"] == "image_url"]
    assert len(images) == 1
    assert images[0]["role"] == "first_frame"
    assert images[0]["image_url"]["url"] == "https://example.com/a.png"


def test_build_frames_body_first_then_last():
    body = nodes_video.build_frames_body(
        MODELS["seedance_2_5"],
        _frames_params(first_frame="https://example.com/a.png", last_frame="https://example.com/b.png"),
    )
    roles = [item["role"] for item in body["content"] if item["type"] == "image_url"]
    assert roles == ["first_frame", "last_frame"]


def test_build_frames_body_ratio_is_adaptive():
    body = nodes_video.build_frames_body(MODELS["seedance_2_5"], _frames_params())
    assert body["ratio"] == "adaptive"


def test_build_frames_body_never_sends_task_type():
    body = nodes_video.build_frames_body(
        MODELS["seedance_2_5"],
        _frames_params(first_frame="https://example.com/a.png", omni_reference_task_type="reference"),
    )
    assert "omni_reference_task_type" not in body


def test_build_frames_body_draft_forces_480p():
    body = nodes_video.build_frames_body(
        MODELS["seedance_2_5"], _frames_params(resolution="4k", draft=True)
    )
    assert body["draft"] is True
    assert body["resolution"] == "480p"


def test_frames_node_schema_has_no_reference_inputs():
    schema = nodes_video.ArkSDSeedance25Frames.define_schema()
    names = {item.id for item in schema.inputs}
    for forbidden in ("reference_images", "reference_videos", "reference_audios", "ratio", "omni_reference_task_type"):
        assert forbidden not in names


def test_frames_body_with_no_frames_or_prompt_has_no_media():
    body = nodes_video.build_frames_body(
        MODELS["seedance_2_5"], _frames_params(prompt="", first_frame=None, last_frame=None)
    )
    assert [item for item in body["content"] if item["type"] != "text"] == []


def test_normalize_images_uses_given_label_prefix(monkeypatch):
    labels = []
    monkeypatch.setattr(
        nodes_video.image_utils,
        "normalize_image",
        lambda value, label: labels.append(label) or "data:image/png;base64,x",
    )
    nodes_video._normalize_images([object()], "first_frame")
    assert labels == ["first_frame_0"]


def test_seedance_26_spec():
    spec = MODELS["seedance_2_6"]
    assert spec.model_id == "doubao-seedance-2-6-261215"
    assert spec.resolutions == ["720p", "1080p", "4k"]
    assert spec.default_resolution == "720p"
    assert spec.duration_min == 4
    assert spec.duration_max == 30
    assert spec.duration_default == 5
    assert spec.max_images == 30
    assert spec.max_videos == 10
    assert spec.max_audios == 10
    assert spec.supports_output_format is True
    assert spec.supports_draft is False
    assert spec.supports_task_type is True
    assert spec.supports_web_search is True


def test_all_models_support_web_search():
    for key, spec in MODELS.items():
        assert spec.supports_web_search is True, key


def test_build_body_sends_web_search_tool():
    body = nodes_video.build_body(MODELS["seedance_2_5"], {
        "prompt": "a cat", "resolution": "720p", "ratio": "adaptive",
        "duration": 5, "seed": -1, "watermark": False, "generate_audio": True,
        "images": [], "videos": [], "audios": [], "web_search": True,
    })
    assert body["tools"] == [{"type": "web_search"}]


def test_build_body_omits_web_search_by_default():
    body = nodes_video.build_body(MODELS["seedance_2_5"], {
        "prompt": "a cat", "resolution": "720p", "ratio": "adaptive",
        "duration": 5, "seed": -1, "watermark": False, "generate_audio": True,
        "images": [], "videos": [], "audios": [],
    })
    assert "tools" not in body


def test_build_frames_body_sends_web_search_tool():
    body = nodes_video.build_frames_body(MODELS["seedance_2_6"], {
        "prompt": "a cat", "resolution": "720p", "duration": 5, "seed": -1,
        "watermark": False, "generate_audio": True, "web_search": True,
        "first_frame": None, "last_frame": None,
    })
    assert body["tools"] == [{"type": "web_search"}]


def test_web_search_input_defaults_off():
    schema = nodes_video.ArkSDSeedance25.define_schema()
    by_id = {i.id: i for i in schema.inputs}
    assert by_id["web_search"].default is False


def test_seedance_26_node_schema():
    schema = nodes_video.ArkSDSeedance26.define_schema()
    by_id = {i.id: i for i in schema.inputs}
    assert by_id["resolution"].options == ["720p", "1080p", "4k"]
    assert "draft" not in by_id
    assert "web_search" in by_id
    assert "output_format" in by_id
    assert "omni_reference_task_type" in by_id


def test_seedance_26_frames_node_schema():
    schema = nodes_video.ArkSDSeedance26Frames.define_schema()
    by_id = {i.id: i for i in schema.inputs}
    assert by_id["resolution"].options == ["720p", "1080p", "4k"]
    assert "draft" not in by_id
    assert "web_search" in by_id
    assert "first_frame" in by_id
    assert "last_frame" in by_id
    assert "reference_images" not in by_id


def test_seedance_26_nodes_registered():
    import importlib.util
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "arksd_package", root / "__init__.py", submodule_search_locations=[str(root)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["arksd_package"] = package
    spec.loader.exec_module(package)
    assert package.NODE_CLASS_MAPPINGS["ArkSD_Seedance26"].__name__ == nodes_video.ArkSDSeedance26.__name__
    assert package.NODE_CLASS_MAPPINGS["ArkSD_Seedance26Frames"].__name__ == nodes_video.ArkSDSeedance26Frames.__name__
    assert package.NODE_DISPLAY_NAME_MAPPINGS["ArkSD_Seedance26"] == "ArkSD Seedance 2.6"
    assert package.NODE_DISPLAY_NAME_MAPPINGS["ArkSD_Seedance26Frames"] == "ArkSD Seedance 2.6 Frames"


def test_seedance_26_flash_spec():
    spec = MODELS["seedance_2_6_flash"]
    assert spec.model_id == "doubao-seedance-2-6-flash-261215"
    assert spec.resolutions == ["480p", "720p", "1080p"]
    assert spec.default_resolution == "480p"
    assert spec.duration_min == 4
    assert spec.duration_max == 30
    assert spec.duration_default == 5
    assert spec.max_images == 10
    assert spec.max_videos == 5
    assert spec.max_audios == 5
    assert spec.supports_output_format is True
    assert spec.supports_draft is False
    assert spec.supports_task_type is False
    assert spec.supports_web_search is True


def test_seedance_26_flash_node_schema():
    schema = nodes_video.ArkSDSeedance26Flash.define_schema()
    by_id = {i.id: i for i in schema.inputs}
    assert by_id["resolution"].options == ["480p", "720p", "1080p"]
    assert by_id["resolution"].default == "480p"
    assert "draft" not in by_id
    assert "omni_reference_task_type" not in by_id
    assert "output_format" in by_id
    assert "web_search" in by_id


def test_seedance_26_flash_node_registered():
    import importlib.util
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "arksd_package", root / "__init__.py", submodule_search_locations=[str(root)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["arksd_package"] = package
    spec.loader.exec_module(package)
    assert package.NODE_CLASS_MAPPINGS["ArkSD_Seedance26Flash"].__name__ == nodes_video.ArkSDSeedance26Flash.__name__
    assert package.NODE_DISPLAY_NAME_MAPPINGS["ArkSD_Seedance26Flash"] == "ArkSD Seedance 2.6 Flash"
