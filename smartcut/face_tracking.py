from __future__ import annotations

import math
from pathlib import Path


MODEL_PATH = (
    Path(__file__).resolve().parent
    / "models"
    / "blaze_face_short_range.tflite"
)


def detect_face_track(
    source: Path,
    clip_start_seconds: float,
    clip_duration: float,
) -> list[tuple[float, float, float]]:
    """
    Detect and smoothly track the dominant face inside one selected clip.

    Returns:
        [(relative_seconds, normalized_center_x, normalized_center_y), ...]

    Coordinates are normalized to 0..1.
    """
    if clip_duration <= 0:
        return []

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"MediaPipe face model not found: {MODEL_PATH}"
        )

    import av
    import mediapipe as mp
    from mediapipe.tasks.python import vision

    options = vision.FaceDetectorOptions(
        base_options=mp.tasks.BaseOptions(
            model_asset_path=str(MODEL_PATH),
        ),
        running_mode=vision.RunningMode.VIDEO,
        min_detection_confidence=0.5,
    )

    # Keep analysis lightweight on CPU, with a maximum of about 300 samples.
    sample_interval = max(
        0.5,
        min(2.0, clip_duration / 150.0),
    )

    raw_points: list[tuple[float, float, float]] = []
    previous_candidate: tuple[float, float] | None = None
    next_sample = 0.0
    last_timestamp_ms = -1

    container = av.open(str(source))

    try:
        if not container.streams.video:
            raise RuntimeError("Source has no video stream.")

        stream = container.streams.video[0]
        time_base = float(stream.time_base)

        seek_timestamp = max(
            0,
            int(clip_start_seconds / time_base),
        )

        container.seek(
            seek_timestamp,
            stream=stream,
            backward=True,
            any_frame=False,
        )

        with vision.FaceDetector.create_from_options(options) as detector:
            for frame in container.decode(stream):
                if frame.time is not None:
                    absolute_time = float(frame.time)
                elif frame.pts is not None:
                    absolute_time = float(frame.pts * stream.time_base)
                else:
                    continue

                relative_time = absolute_time - clip_start_seconds

                if relative_time < -0.08:
                    continue

                if relative_time > clip_duration + 0.05:
                    break

                if relative_time + 0.02 < next_sample:
                    continue

                next_sample = max(0.0, relative_time) + sample_interval

                rgb = frame.to_ndarray(format="rgb24")
                frame_height, frame_width = rgb.shape[:2]

                if frame_width <= 0 or frame_height <= 0:
                    continue

                timestamp_ms = max(
                    last_timestamp_ms + 1,
                    int(round(max(0.0, relative_time) * 1000)),
                )
                last_timestamp_ms = timestamp_ms

                image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb,
                )

                result = detector.detect_for_video(
                    image,
                    timestamp_ms,
                )

                candidates: list[tuple[float, float, float]] = []

                for detection in result.detections or []:
                    box = detection.bounding_box

                    if box.width <= 0 or box.height <= 0:
                        continue

                    center_x = (
                        box.origin_x + box.width / 2
                    ) / frame_width

                    center_y = (
                        box.origin_y + box.height / 2
                    ) / frame_height

                    area = (
                        box.width * box.height
                    ) / (frame_width * frame_height)

                    candidates.append((
                        max(0.0, min(1.0, center_x)),
                        max(0.0, min(1.0, center_y)),
                        area,
                    ))

                if not candidates:
                    continue

                if previous_candidate is None:
                    chosen = max(candidates, key=lambda item: item[2])
                else:
                    nearest = min(
                        candidates,
                        key=lambda item: math.hypot(
                            item[0] - previous_candidate[0],
                            item[1] - previous_candidate[1],
                        ),
                    )

                    distance = math.hypot(
                        nearest[0] - previous_candidate[0],
                        nearest[1] - previous_candidate[1],
                    )

                    # Continue following the same face when possible.
                    # Switch to the largest face if the previous one disappears.
                    if distance <= 0.42:
                        chosen = nearest
                    else:
                        chosen = max(
                            candidates,
                            key=lambda item: item[2],
                        )

                previous_candidate = (chosen[0], chosen[1])

                raw_points.append((
                    max(0.0, min(clip_duration, relative_time)),
                    chosen[0],
                    chosen[1],
                ))

    finally:
        container.close()

    if not raw_points:
        return []

    # Remove duplicate or non-increasing timestamps.
    raw_points.sort(key=lambda item: item[0])

    unique_points: list[tuple[float, float, float]] = []
    for point in raw_points:
        if unique_points and point[0] <= unique_points[-1][0]:
            continue
        unique_points.append(point)

    if not unique_points:
        return []

    # Smooth small movements so the crop does not shake.
    smoothed: list[tuple[float, float, float]] = [
        unique_points[0]
    ]

    for timestamp, target_x, target_y in unique_points[1:]:
        previous_time, previous_x, previous_y = smoothed[-1]

        delta_time = max(0.001, timestamp - previous_time)

        distance = math.hypot(
            target_x - previous_x,
            target_y - previous_y,
        )

        # A large jump is likely a scene cut or a different speaker.
        if distance > 0.42:
            smooth_x = target_x
            smooth_y = target_y
        else:
            alpha = 1.0 - math.exp(-delta_time / 0.55)
            smooth_x = previous_x + (target_x - previous_x) * alpha
            smooth_y = previous_y + (target_y - previous_y) * alpha

        smoothed.append((
            timestamp,
            max(0.0, min(1.0, smooth_x)),
            max(0.0, min(1.0, smooth_y)),
        ))

    # Hold the detected position before the first and after the last sample.
    first_time, first_x, first_y = smoothed[0]
    last_time, last_x, last_y = smoothed[-1]

    if first_time > 0:
        smoothed.insert(0, (0.0, first_x, first_y))

    if last_time < clip_duration:
        smoothed.append((
            clip_duration,
            last_x,
            last_y,
        ))

    return smoothed


def coordinate_expression(
    track: list[tuple[float, float, float]],
    axis: str,
) -> str:
    """
    Build a balanced FFmpeg time-based piecewise-linear expression.
    """
    if axis not in {"x", "y"}:
        raise ValueError("Tracking axis must be x or y.")

    if not track:
        return "0.500000"

    value_index = 1 if axis == "x" else 2

    points = [
        (float(point[0]), float(point[value_index]))
        for point in track
    ]

    if len(points) == 1:
        return f"{points[0][1]:.6f}"

    def interpolate(interval_index: int) -> str:
        start_time, start_value = points[interval_index]
        end_time, end_value = points[interval_index + 1]

        duration = max(0.001, end_time - start_time)

        return (
            f"({start_value:.6f}"
            f"+({end_value - start_value:.6f})"
            f"*(t-{start_time:.6f})/{duration:.6f})"
        )

    def build_tree(first_interval: int, last_interval: int) -> str:
        if first_interval == last_interval:
            return interpolate(first_interval)

        middle = (first_interval + last_interval) // 2
        boundary_time = points[middle + 1][0]

        left_expression = build_tree(first_interval, middle)
        right_expression = build_tree(middle + 1, last_interval)

        return (
            f"if(lt(t,{boundary_time:.6f}),"
            f"{left_expression},"
            f"{right_expression})"
        )

    first_time, first_value = points[0]
    last_time, last_value = points[-1]

    tree = build_tree(0, len(points) - 2)

    return (
        f"if(lt(t,{first_time:.6f}),"
        f"{first_value:.6f},"
        f"if(lt(t,{last_time:.6f}),"
        f"{tree},"
        f"{last_value:.6f}))"
    )
