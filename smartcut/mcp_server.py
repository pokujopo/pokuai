from __future__ import annotations

import importlib.metadata
from typing import Any, Literal

# POKUAI_MCP_VIDEO_PLAYER_V1
import os
from urllib.parse import urlsplit

from mcp.server.apps import Apps, ResourceCsp, client_supports_apps
from mcp.server.mcpserver.resources import TextResource
from mcp.server.mcpserver.context import Context
from starlette.requests import Request
from .mcp_preview import issue_preview_ticket, starlette_media_response


from mcp.server import MCPServer

from .mcp_jobs import cancel_job, create_clips_job, get_job_status, list_job_clips


def _engine_version() -> str:
    try:
        return importlib.metadata.version("pokuai-engine")
    except importlib.metadata.PackageNotFoundError:
        return "source-checkout"




_VIDEO_PLAYER_HTML = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>PokuAI Video Preview</title>
<style>
:root{color-scheme:light dark;font-family:Inter,ui-sans-serif,system-ui,sans-serif;--host-max-height:100vh}
*{box-sizing:border-box}
html,body{min-width:0;min-height:100%;margin:0}
body{padding:12px;background:transparent;color:var(--color-text-primary,#e5e7eb)}
.card{width:100%;max-width:1080px;margin:0 auto;border:1px solid var(--color-border-primary,rgba(128,128,128,.3));border-radius:16px;overflow:hidden;background:var(--color-background-primary,rgba(128,128,128,.06))}
.head{padding:12px 14px;display:flex;align-items:center;justify-content:space-between;gap:12px}.title{font-size:14px;font-weight:650;overflow-wrap:anywhere}.meta{font-size:12px;opacity:.72;margin-top:4px}
.player-wrap{min-width:0;padding:8px 14px 12px;display:flex;align-items:center;justify-content:center;background:#090909}
.player{display:block;width:auto;height:auto;max-width:100%;max-height:min(76vh,820px,var(--host-max-height));object-fit:contain;background:#000;border-radius:8px}
.status{padding:10px 14px;font-size:12px;opacity:.8}.status.error{color:#ef4444;opacity:1}.footer{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:0 14px 14px}.pill{font-size:11px;border:1px solid var(--color-border-primary,rgba(128,128,128,.35));border-radius:999px;padding:4px 8px;opacity:.85}
button{border:1px solid var(--color-border-primary,rgba(128,128,128,.4));border-radius:9px;background:transparent;color:inherit;padding:8px 12px;cursor:pointer;font:inherit;font-size:12px}button:hover{background:rgba(128,128,128,.12)}button:disabled{opacity:.55;cursor:wait}
/* POKUAI_MCP_PLAYER_LAYOUT_V2: host fullscreen fills the available app viewport. */
html.host-fullscreen,html.host-fullscreen body{width:100%;height:100%;min-height:100%;overflow:hidden}
html.host-fullscreen body{padding:8px}
html.host-fullscreen .card{width:100%;max-width:none;height:calc(100dvh - 16px);display:grid;grid-template-rows:auto minmax(0,1fr) auto auto}
html.host-fullscreen .player-wrap{min-height:0;overflow:hidden;padding:6px 12px}
html.host-fullscreen .player{max-width:100%;max-height:100%;width:auto;height:auto}
html.host-fullscreen .status{padding:4px 14px}
/* Browser-native fullscreen is a fallback for hosts that decline app fullscreen. */
html:fullscreen,html:fullscreen body{width:100%;height:100%;min-height:100%;overflow:hidden}
html:fullscreen body{padding:8px}
html:fullscreen .card{width:100%;max-width:none;height:calc(100dvh - 16px);display:grid;grid-template-rows:auto minmax(0,1fr) auto auto}
html:fullscreen .player-wrap{min-height:0;overflow:hidden;padding:6px 12px}
html:fullscreen .player{max-width:100%;max-height:100%;width:auto;height:auto}
@media(max-width:560px){body{padding:6px}.card{border-radius:12px}.head{padding:10px}.player-wrap{padding:6px}.footer{padding:0 10px 10px;gap:6px}}
@media(max-height:620px){.player{max-height:66vh}}
</style>
</head>
<body>
<div class="card" id="app-card">
  <div class="head"><div><div class="title" id="title">PokuAI Video Preview</div><div class="meta" id="meta">Waiting for a completed PokuAI clip…</div></div><span class="pill">POKUAI</span></div>
  <div class="player-wrap"><video id="player" class="player" controls playsinline preload="metadata"></video></div>
  <div class="status" id="status" role="status">Waiting for preview data from PokuAI…</div>
  <div class="footer"><span class="pill" id="resolution">Resolution —</span><span class="pill" id="duration">Duration —</span><span class="pill" id="captions">Captions —</span><span class="pill" id="watermark">Watermark —</span><button id="fullscreen" type="button" aria-pressed="false">Expand player</button></div>
</div>
<script>
(function(){
  const player=document.getElementById('player');
  const status=document.getElementById('status');
  const expandButton=document.getElementById('fullscreen');
  let initialized=false;
  let hostContext=null;
  let nextRequestId=1;
  const pendingRequests=new Map();

  function setStatus(text,isError){status.textContent=text;status.className=isError?'status error':'status';}
  function unwrap(params){
    if(params&&params.structuredContent&&typeof params.structuredContent==='object')return params.structuredContent;
    const content=(params&&Array.isArray(params.content))?params.content:[];
    for(const item of content){if(item&&item.type==='text'&&typeof item.text==='string'){try{return JSON.parse(item.text)}catch(_){}}}
    return params||{};
  }
  function applyDisplayMode(mode){
    if(mode!=='inline'&&mode!=='fullscreen')return;
    const expanded=mode==='fullscreen';
    document.documentElement.classList.toggle('host-fullscreen',expanded);
    if(hostContext)hostContext.displayMode=mode;
    expandButton.textContent=expanded?'Return to inline':'Expand player';
    expandButton.setAttribute('aria-pressed',String(expanded));
  }
  function updateHostContext(context){
    if(!context||typeof context!=='object')return;
    hostContext=Object.assign({},hostContext||{},context);
    if(hostContext.containerDimensions&&typeof hostContext.containerDimensions.maxHeight==='number'){
      document.documentElement.style.setProperty('--host-max-height',hostContext.containerDimensions.maxHeight+'px');
    }
    if(hostContext.displayMode)applyDisplayMode(hostContext.displayMode);
  }
  function requestHostDisplayMode(mode){
    const available=hostContext&&hostContext.availableDisplayModes;
    if(!Array.isArray(available)||!available.includes(mode)){
      return Promise.resolve({mode:(hostContext&&hostContext.displayMode)||'inline',unsupported:true});
    }
    const id=nextRequestId++;
    return new Promise(function(resolve){
      const timer=setTimeout(function(){
        pendingRequests.delete(id);
        resolve({mode:(hostContext&&hostContext.displayMode)||'inline',timeout:true});
      },8000);
      pendingRequests.set(id,{resolve:resolve,timer:timer});
      window.parent.postMessage({jsonrpc:'2.0',id:id,method:'ui/request-display-mode',params:{mode:mode}},'*');
    });
  }
  async function toggleExpandedView(){
    expandButton.disabled=true;
    try{
      if(document.fullscreenElement){
        await document.exitFullscreen();
        return;
      }
      const currentMode=(hostContext&&hostContext.displayMode)|| (document.documentElement.classList.contains('host-fullscreen')?'fullscreen':'inline');
      const targetMode=currentMode==='fullscreen'?'inline':'fullscreen';
      const result=await requestHostDisplayMode(targetMode);
      if(result&&result.mode){
        applyDisplayMode(result.mode);
        if(result.mode===targetMode){
          setStatus(targetMode==='fullscreen'?'Expanded player. Use Return to inline to go back.':'Returned to inline player.',false);
          return;
        }
      }
      // Fallback: request browser fullscreen for the complete player card, not only the video.
      if(document.documentElement.requestFullscreen){
        await document.documentElement.requestFullscreen();
        setStatus('Browser fullscreen opened. Press Esc to return.',false);
        return;
      }
      setStatus('This MCP host did not grant app fullscreen. Use the video controls’ fullscreen button instead.',true);
    }catch(error){
      setStatus('Could not expand the player: '+(error&&error.message?error.message:'fullscreen request was rejected.'),true);
    }finally{
      expandButton.disabled=false;
      syncExpandButton();
    }
  }
  function syncExpandButton(){
    const browserFullscreen=!!document.fullscreenElement;
    if(browserFullscreen){
      expandButton.textContent='Exit fullscreen';
      expandButton.setAttribute('aria-pressed','true');
    }else if(document.documentElement.classList.contains('host-fullscreen')){
      expandButton.textContent='Return to inline';
      expandButton.setAttribute('aria-pressed','true');
    }else{
      expandButton.textContent='Expand player';
      expandButton.setAttribute('aria-pressed','false');
    }
  }
  function render(data){
    if(!data||data.status!=='preview_ready'||typeof data.stream_url!=='string'){
      setStatus((data&&data.error)||'PokuAI did not provide a playable preview.',true);return;
    }
    document.getElementById('title').textContent=data.title||'PokuAI clip';
    document.getElementById('meta').textContent='Job '+(data.job_id||'')+' · '+(data.clip_id||'');
    document.getElementById('resolution').textContent='Resolution '+(data.resolution||'—');
    document.getElementById('duration').textContent='Duration '+(Number(data.duration_seconds||0).toFixed(1))+'s';
    document.getElementById('captions').textContent='Captions '+(data.captions_enabled?'On':'Off');
    document.getElementById('watermark').textContent='Watermark '+(data.watermark_enabled?'On':'Off');
    player.src=data.stream_url;
    player.load();
    setStatus('Ready to play · preview link expires in '+Math.round((data.expires_in_seconds||0)/60)+' minutes.',false);
  }
  window.addEventListener('message',function(event){
    if(event.source!==window.parent)return;
    const msg=event.data;
    if(!msg||msg.jsonrpc!=='2.0')return;

    if(msg.id===0&&msg.result&&!initialized){
      initialized=true;
      updateHostContext(msg.result.hostContext||{});
      window.parent.postMessage({jsonrpc:'2.0',method:'ui/notifications/initialized',params:{}},'*');
      syncExpandButton();
      return;
    }
    if(msg.id!==undefined&&pendingRequests.has(msg.id)){
      const pending=pendingRequests.get(msg.id);
      pendingRequests.delete(msg.id);
      clearTimeout(pending.timer);
      pending.resolve(msg.result||{mode:(hostContext&&hostContext.displayMode)||'inline',error:msg.error||null});
      return;
    }
    if(msg.method==='ui/notifications/host-context-changed'){
      const changed=(msg.params&&msg.params.hostContext)||msg.params||{};
      updateHostContext(changed);
      syncExpandButton();
      return;
    }
    if(msg.method==='ui/notifications/tool-result')render(unwrap(msg.params));
    if(msg.method==='ui/notifications/tool-input-partial')setStatus('Preparing PokuAI preview…',false);
  });

  expandButton.addEventListener('click',toggleExpandedView);
  document.addEventListener('fullscreenchange',syncExpandButton);
  player.addEventListener('loadedmetadata',function(){
    const width=player.videoWidth,height=player.videoHeight;
    if(width>0&&height>0)player.style.aspectRatio=width+' / '+height;
    setStatus('Video loaded ('+width+' × '+height+'). Press Play to watch.',false);
  });
  player.addEventListener('error',function(){setStatus('Unable to load the preview stream. Check that PokuAI is running and the preview link has not expired.',true);});
  window.parent.postMessage({jsonrpc:'2.0',id:0,method:'ui/initialize',params:{protocolVersion:'2026-01-26',appInfo:{name:'PokuAI Video Player',version:'2.0.0'},appCapabilities:{availableDisplayModes:['inline','fullscreen']}}},'*');
})();
</script>
</body></html>"""


def _build_pokuai_video_player_resource(preview_origin: str) -> TextResource:
    """Build the ChatGPT-compatible MCP Apps video resource."""
    # POKUAI_MCP_LOOPBACK_PLAYBACK_V1
    return TextResource(
        uri='ui://pokuai/video-player-v2.html',
        name='pokuai-video-player',
        title='PokuAI Video Player',
        description='Play a completed PokuAI MP4 clip inline.',
        mime_type="text/html;profile=mcp-app",
        meta={
            "ui": {
                "csp": ResourceCsp(
                    connect_domains=[preview_origin],
                    resource_domains=[preview_origin],
                ).model_dump(by_alias=True, exclude_none=True),
                "prefersBorder": True,
            },
            "openai/ui": {
                "permissions": {"loopbackNetwork": {}},
                "availableDisplayModes": ["inline", "fullscreen"],
                "preferredDisplayMode": "fullscreen",
            },
        },
        text=_VIDEO_PLAYER_HTML,
    )

def create_server(preview_base_url: str | None = None) -> MCPServer:
    # POKUAI_MCP_VIDEO_PLAYER_V1
    apps = Apps()
    preview_base = (preview_base_url or os.getenv('POKUAI_PREVIEW_BASE_URL', 'http://127.0.0.1:8766')).rstrip('/')
    parsed_preview = urlsplit(preview_base)
    if parsed_preview.scheme not in {'http', 'https'} or not parsed_preview.netloc:
        raise ValueError('POKUAI preview base URL must be an HTTP(S) origin.')
    preview_origin = f"{parsed_preview.scheme}://{parsed_preview.netloc}"
    apps.add_resource(_build_pokuai_video_player_resource(preview_origin))

    # POKUAI_MCP_VIDEO_PLAYER_V1
    @apps.tool(
        resource_uri="ui://pokuai/video-player-v2.html",
        visibility=["model", "app"],
        title="Play a PokuAI clip",
        description="Open a completed PokuAI clip in an inline video player in the chat.",
    )
    def pokuai_preview_clip(job_id: str, clip_id: str, ctx: Context) -> dict[str, Any]:
        """Play a completed PokuAI local MP4 clip in the chat when supported."""
        result = issue_preview_ticket(job_id, clip_id, preview_base)
        result["mcp_apps_supported_by_client"] = client_supports_apps(ctx)
        result["message"] = (
            "PokuAI clip preview is ready. The player is attached to this tool result."
            if result["mcp_apps_supported_by_client"]
            else "PokuAI clip is ready. This MCP client did not negotiate MCP Apps; use the output_path in a local video player."
        )
        return result

    server = MCPServer(
        "pokuai",
        title="PokuAI Local Video Engine",
        description="Local-first AI video clipping and caption generation.",
        instructions=(
            "You control the user's local PokuAI video engine. Use "
            "pokuai_get_capabilities before starting a job. For a YouTube URL "
            "or local video path, call pokuai_create_clips. It returns a job_id; "
            "poll pokuai_get_job_status until completed, then call "
            "pokuai_list_clips. Do not claim clips are ready before the job is "
            "completed. Local clip files are written under the user's configured "
            "PokuAI output directory. Only process sources the user asked you to use."
        ),
        version=_engine_version(),
        log_level=None,
        extensions=[apps],
    )

    @server.tool()
    def pokuai_get_capabilities() -> dict[str, Any]:
        """Describe PokuAI's local video processing features and tool workflow."""
        return {
            "product": "PokuAI",
            "engine_version": _engine_version(),
            "sources": ["HTTPS YouTube URL", "local video file path"],
            "outputs": ["MP4 clips", "captions", "clip metadata", "local manifest"],
            "options": {
                "clip_duration_seconds": {"minimum": 15, "maximum": 600, "default": 120},
                "max_clips": {"minimum": 1, "maximum": 50, "default": 5},
                "aspect_ratio": ["9:16", "1:1", "4:5", "16:9"],
                "framing_style": [
                    "auto", "smart_fullscreen_crop", "original_blur_background",
                    "clean_canvas", "split_screen", "podcast_cinematic",
                ],
                "caption_template": ["classic", "bold_highlight", "clean", "boxed"],
            },
            "workflow": [
                "pokuai_create_clips", "pokuai_get_job_status", "pokuai_list_clips"
            ],
            "processing": "Runs on this computer using the installed PokuAI engine.",
        }

    @server.tool()
    def pokuai_create_clips(
        video_source: str,
        clip_duration_seconds: int = 120,
        max_clips: int = 5,
        aspect_ratio: Literal["9:16", "1:1", "4:5", "16:9"] = "9:16",
        framing_style: Literal[
            "auto", "smart_fullscreen_crop", "original_blur_background",
            "clean_canvas", "split_screen", "podcast_cinematic",
        ] = "auto",
        captions_enabled: bool = True,
        caption_template: Literal["classic", "bold_highlight", "clean", "boxed"] = "bold_highlight",
        watermark_enabled: bool = True,
        watermark_text: str = "POKUAI",
    ) -> dict[str, Any]:
        """Create short clips from a local video path or supported YouTube URL."""
        return create_clips_job(
            video_source,
            clip_duration_seconds=clip_duration_seconds,
            max_clips=max_clips,
            aspect_ratio=aspect_ratio,
            framing_style=framing_style,
            captions_enabled=captions_enabled,
            caption_template=caption_template,
            watermark_enabled=watermark_enabled,
            watermark_text=watermark_text,
        )

    @server.tool()
    def pokuai_get_job_status(job_id: str) -> dict[str, Any]:
        """Get the progress and current state of a PokuAI SmartCut job."""
        return get_job_status(job_id)

    @server.tool()
    def pokuai_list_clips(job_id: str) -> dict[str, Any]:
        """List completed clips, including their local paths and metadata."""
        return list_job_clips(job_id)

    @server.tool()
    def pokuai_cancel_job(job_id: str) -> dict[str, Any]:
        """Request cancellation at the next safe SmartCut processing checkpoint."""
        return cancel_job(job_id)


    # POKUAI_MCP_VIDEO_PLAYER_V1
    @server.custom_route("/media/{token}", methods=["GET", "HEAD"], name="pokuai_preview_media", include_in_schema=False)
    async def pokuai_preview_media(request: Request):
        """Serve only a short-lived token issued for a verified PokuAI manifest clip."""
        return starlette_media_response(
            request.path_params.get("token", ""),
            request.method,
            request.headers.get("range"),
        )

    return server
