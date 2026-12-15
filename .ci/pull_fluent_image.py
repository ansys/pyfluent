"""
Pull a Fluent Docker image based on the FLUENT_IMAGE_TAG environment variable.
"""

import re
import subprocess
import time

from ansys.fluent.core import config
from ansys.fluent.core.execution.docker.utils import get_ghcr_fluent_image_name

MAX_RETRIES = 5
BASE_DELAY = 1.0  # seconds


def pull_fluent_image():  # pylint: disable=missing-raises-doc
    """Pull Fluent Docker image and clean up dangling images."""
    fluent_image_tag = config.fluent_image_tag
    image_name = get_ghcr_fluent_image_name(fluent_image_tag)
    separator = "@" if fluent_image_tag.startswith("sha256") else ":"
    full_image_name = f"{image_name}{separator}{fluent_image_tag}"

    # Retry logic for handling rate limits (429 errors)

    for attempt in range(MAX_RETRIES):
        try:
            result = subprocess.run(
                ["docker", "pull", full_image_name],
                check=True,
                capture_output=True,
                text=True,
            )
            if result.stdout:
                print(result.stdout, end="")
            print(f"Successfully pulled Docker image: {full_image_name}")
            break  # Success, exit retry loop
        except subprocess.CalledProcessError as e:
            stderr_output = (e.stderr or "").lower()

            # GHCR may report throttling only as "error from registry: retry-after: <N>ms"
            if any(
                marker in stderr_output
                for marker in ("toomanyrequests", "429", "retry-after")
            ):
                if attempt < MAX_RETRIES - 1:
                    # Parse retry-after hint if available
                    retry_after = None
                    match = re.search(r"retry-after:\s*([\d.]+)\s*ms", stderr_output)
                    if match:
                        retry_after = float(match.group(1)) / 1000

                    # The registry hint can be only a few ms, so never wait less
                    # than the exponential backoff.
                    delay = max(retry_after or 0.0, BASE_DELAY * (2**attempt))

                    print(
                        f"Registry rate limit hit, retrying in {delay:.2f} seconds... (attempt {attempt + 1}/{MAX_RETRIES})"
                    )
                    time.sleep(delay)
                else:
                    print(
                        "Max retries reached. Failed to pull image due to rate limiting."
                    )
                    print("docker pull stderr output:\n" + (e.stderr or ""))
                    raise
            else:
                # Not a rate limit error, re-raise immediately
                print("docker pull stderr output:\n" + (e.stderr or ""))
                raise

    subprocess.run(["docker", "image", "prune", "-f"], check=True)


if __name__ == "__main__":
    pull_fluent_image()
