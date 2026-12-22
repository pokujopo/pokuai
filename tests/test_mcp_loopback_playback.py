from smartcut.mcp_server import _build_pokuai_video_player_resource


def test_video_resource_requests_chatgpt_loopback_network_access():
    origin = "http://127.0.0.1:8765"
    resource = _build_pokuai_video_player_resource(origin)

    assert resource.mime_type == "text/html;profile=mcp-app"
    assert resource.meta is not None

    ui_meta = resource.meta["ui"]
    assert origin in ui_meta["csp"]["connectDomains"]
    assert origin in ui_meta["csp"]["resourceDomains"]

    openai_meta = resource.meta["openai/ui"]
    assert openai_meta["permissions"]["loopbackNetwork"] == {}
    assert openai_meta["availableDisplayModes"] == ["inline", "fullscreen"]
    assert openai_meta["preferredDisplayMode"] == "fullscreen"


def test_video_resource_keeps_existing_player_html():
    resource = _build_pokuai_video_player_resource("http://127.0.0.1:8765")
    assert "<video" in resource.text
    assert "PokuAI" in resource.text
