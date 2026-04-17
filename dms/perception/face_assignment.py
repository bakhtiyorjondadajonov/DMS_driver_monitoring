"""Driver vs. passenger assignment by horizontal face position."""

from __future__ import annotations

from dms.perception.schemas import FaceResult, FaceRole


def assign_roles(
    faces: list[FaceResult],
    *,
    enable_passenger: bool = True,
) -> list[FaceResult]:
    """Assign driver/passenger roles to detected faces.

    Rules:
    - 0 faces: return empty list
    - 1 face: always assigned DRIVER
    - 2+ faces: leftmost (lowest bbox_center_x) is DRIVER,
                next is PASSENGER (or UNKNOWN if passenger tracking disabled),
                remaining faces get UNKNOWN

    Args:
        faces: List of FaceResult with face_detected=True.
        enable_passenger: If False, only the driver gets a role;
                          all others get UNKNOWN.

    Returns:
        New list of FaceResult with roles assigned.
    """
    detected = [f for f in faces if f.face_detected]

    if not detected:
        return []

    sorted_faces = sorted(detected, key=lambda f: f.bbox_center_x)

    if len(sorted_faces) == 1:
        return [sorted_faces[0].model_copy(update={"role": FaceRole.DRIVER})]

    result: list[FaceResult] = []
    for i, face in enumerate(sorted_faces):
        if i == 0:
            result.append(face.model_copy(update={"role": FaceRole.DRIVER}))
        elif i == 1 and enable_passenger:
            result.append(face.model_copy(update={"role": FaceRole.PASSENGER}))
        else:
            result.append(face.model_copy(update={"role": FaceRole.UNKNOWN}))

    return result
