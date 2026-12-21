"""Regression tests for utils streamed uploads."""

# Run pytest before application imports so the suite loads its own dependency setup.
if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main([__file__, "-o", "addopts=", "-v"]))


import pytest
from io import BytesIO
from RosettaX.utils.streamed_uploads import (
    build_streamed_upload_error_token,
    resolve_streamed_upload,
    stage_streamed_upload,
)


def test_streamed_upload_round_trip_uses_an_opaque_token(tmp_path) -> None:
    """Check streamed upload round trip uses an opaque token."""
    upload = stage_streamed_upload(
        stream=BytesIO(b"FCS payload"),
        filename="../sample file.fcs",
        content_length=11,
        staging_directory=tmp_path,
        max_upload_bytes=100,
    )

    assert upload.token.startswith("rosettax-upload://")
    assert "sample" not in upload.token
    assert upload.filename == "sample_file.fcs"
    assert upload.size_bytes == 11
    assert upload.file_path.read_bytes() == b"FCS payload"

    resolved = resolve_streamed_upload(
        upload.token,
        staging_directory=tmp_path,
        max_upload_bytes=100,
    )
    assert resolved == upload


def test_streamed_upload_rejects_oversized_content_and_removes_partial_file(
    tmp_path,
) -> None:
    """Check streamed upload rejects oversized content and removes partial file."""
    with pytest.raises(ValueError, match="maximum supported size"):
        stage_streamed_upload(
            stream=BytesIO(b"too large"),
            filename="sample.fcs",
            staging_directory=tmp_path,
            max_upload_bytes=3,
        )

    assert list(tmp_path.iterdir()) == []


def test_json_upload_limit_is_per_file_and_preserves_fcs_limit(tmp_path) -> None:
    """Accept the exact JSON boundary and larger FCS files."""
    limit = 1024**2
    for filename, size in (("record.json", limit), ("sample.fcs", limit + 1)):
        upload = stage_streamed_upload(
            stream=BytesIO(bytes(size)), filename=filename, staging_directory=tmp_path,
        )
        assert resolve_streamed_upload(upload.token, staging_directory=tmp_path).size_bytes == size

    for content_length in (None, limit + 1):
        with pytest.raises(ValueError, match="1 MiB"):
            stage_streamed_upload(
                stream=BytesIO(bytes(limit + 1)), filename="record.JSON",
                content_length=content_length, staging_directory=tmp_path,
            )

    with pytest.raises(ValueError, match="3 B"):
        stage_streamed_upload(
            stream=BytesIO(b"1234"), filename="record.json", staging_directory=tmp_path, max_upload_bytes=3,
        )


def test_streamed_upload_rejects_unsupported_extensions(tmp_path) -> None:
    """Check streamed upload rejects unsupported extensions."""
    with pytest.raises(ValueError, match="Unsupported uploaded file type"):
        stage_streamed_upload(
            stream=BytesIO(b"payload"),
            filename="sample.txt",
            staging_directory=tmp_path,
        )


def test_streamed_upload_propagates_browser_bridge_errors(tmp_path) -> None:
    """Check streamed upload propagates browser bridge errors."""
    with pytest.raises(ValueError, match="connection failed"):
        resolve_streamed_upload(
            build_streamed_upload_error_token("connection failed"),
            staging_directory=tmp_path,
        )
