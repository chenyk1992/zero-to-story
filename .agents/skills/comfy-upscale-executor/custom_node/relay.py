from __future__ import annotations

import shutil
import tempfile
import weakref
from fractions import Fraction
from pathlib import Path

import av
import comfy.model_management
import folder_paths
import nodes
import torch
from comfy.ldm.wan.model_vsr import relay_keyframes
from comfy_api.latest import InputImpl, io
from comfy_api.latest._input_impl.video_types import BT709_NCL, set_video_color_properties
from comfy_extras.nodes_wan import RelayVSRConditioning, VSRDecode

from .node_compat import node_output_value, video_frame_sequence
from .window_plan import decode_intervals


def _encode(path, fps, images, samples, vae, factor, detail):
    count, height, width = images.shape[:3]
    keys = relay_keyframes(count)
    if samples.shape[2] != len(keys):
        raise ValueError("RelayVSR latent keyframe count mismatch")
    with av.open(str(path), 'w', format='mp4') as container:
        stream = container.add_stream('libx264', rate=fps)
        stream.width, stream.height = width * factor, height * factor
        stream.pix_fmt = 'yuv420p'
        stream.options = {'crf': '16', 'preset': 'fast', 'tune': 'zerolatency', 'threads': '4'}
        set_video_color_properties(stream.codec_context, 'sRGB')
        written = 0
        for lo, hi, first, stop in decode_intervals(keys, count):
            comfy.model_management.throw_exception_if_processing_interrupted()
            latent = {'samples': samples[:, :, lo:hi]}
            result = VSRDecode.execute(vae, latent, images[first:stop], detail)
            pixels = video_frame_sequence(node_output_value(result), 'RelayVSR')
            if tuple(pixels.shape) != (stop - first, stream.height, stream.width, 3):
                raise ValueError(f'Unexpected RelayVSR output shape {tuple(pixels.shape)}')
            # The shared keyframe seeds the next interval but was already encoded.
            for index in range(written - first, stop - first):
                rgb = pixels[index].mul(255).round_().clamp_(0, 255).to('cpu', torch.uint8)
                frame = av.VideoFrame.from_ndarray(rgb.contiguous().numpy(), format='rgb24')
                frame = frame.reformat(format='yuv420p', dst_colorspace=BT709_NCL)
                set_video_color_properties(frame, 'sRGB')
                frame.pts, frame.time_base = written, 1 / fps
                for packet in stream.encode(frame):
                    container.mux(packet)
                written += 1
            del pixels, result
        if written != count:
            raise ValueError('RelayVSR output frame count mismatch')
        for packet in stream.encode():
            container.mux(packet)


class CanvasRelayVSRUpscale(io.ComfyNode):
    @classmethod
    def define_schema(cls):
        return io.Schema(
            node_id='CanvasRelayVSRUpscale', display_name='Canvas RelayVSR', category='video/upscale',
            inputs=[io.Video.Input('video'), io.Model.Input('model'), io.Vae.Input('vae'),
                    io.Int.Input('start_frame', default=0, min=0, max=100000000),
                    io.Int.Input('frame_count', default=120, min=1, max=1000000),
                    io.Int.Input('factor', default=4, min=2, max=4, step=2),
                    io.Float.Input('detail', default=0.7, min=0, max=1, step=0.01)],
            outputs=[io.Video.Output()],
        )

    @classmethod
    def execute(cls, video, model, vae, start_frame, frame_count, factor, detail):
        fps = Fraction(video.get_frame_rate())
        if fps <= 0 or start_frame < 0 or not 1 <= frame_count <= 15 * fps:
            raise ValueError('Invalid RelayVSR frame range')
        if factor not in (2, 4) or not 0 <= detail <= 1 or vae.first_stage_model.upscale_factor != factor:
            raise ValueError('Invalid RelayVSR factor, decoder or detail')
        if model.model.diffusion_model.latent_stride != 16 // factor:
            raise ValueError('RelayVSR model and decoder scales do not match')
        selection = video.as_trimmed(float(start_frame / fps), float(frame_count / fps), strict_duration=True)
        if selection is None:
            raise ValueError('RelayVSR selection is outside the source')
        images = selection.get_components().images[..., :3]
        if images.shape[0] != frame_count:
            raise ValueError(f'Expected {frame_count} source frames, decoded {images.shape[0]}')
        positive, latent = RelayVSRConditioning.execute(model, images).result
        sampled = nodes.KSampler().sample(
            model=model, seed=42, steps=1, cfg=1.0, sampler_name='euler', scheduler='simple',
            positive=positive, negative=positive, latent_image=latent, denoise=1.0,
        )[0]['samples']
        del positive, latent
        scratch = Path(tempfile.mkdtemp(prefix='canvas-relayvsr-', dir=folder_paths.get_temp_directory()))
        try:
            path = scratch / 'video.mp4'
            _encode(path, fps, images, sampled, vae, factor, detail)
            output = InputImpl.VideoFromFile(str(path))
            weakref.finalize(output, shutil.rmtree, str(scratch), ignore_errors=True)
            return io.NodeOutput(output)
        except Exception:
            shutil.rmtree(scratch, ignore_errors=True)
            raise
