from io import StringIO
from typing import Protocol

import requests


class Network(Protocol):
    """The part of a clustergrammer network used to upload it."""

    dat: dict[str, str | None]

    def write_matrix_to_tsv(self) -> str: ...


def get_clustergrammer_link(
    net: Network, filename: str | None = None, timeout: float = 30
) -> str:
    """
    Upload a matrix to Clustergrammer and return the link to the result.

    Parameters
    ----------
    net : Network
        The clustergrammer network to upload when ``filename`` is None.
    filename : str, optional
        Path of a matrix file to upload instead of the network.
    timeout : float, optional
        Seconds to wait for the Clustergrammer server (default 30).

    Returns
    -------
    str
        The link returned by the Clustergrammer server.

    Raises
    ------
    FileNotFoundError
        If ``filename`` does not exist.
    RuntimeError
        If the upload fails or the server answers with an error status.
    """
    clustergrammer_url = "http://amp.pharm.mssm.edu/clustergrammer/matrix_upload/"
    if filename is None:
        file_string = net.write_matrix_to_tsv()
        file_obj = StringIO(file_string)
        if "filename" not in net.dat or net.dat["filename"] is None:
            fake_filename = "Network.txt"
        else:
            fake_filename = net.dat["filename"]
        files = {"file": (fake_filename, file_obj)}
        response = _post_matrix(clustergrammer_url, files, timeout)
    else:
        try:
            file_obj = open(filename)
        except FileNotFoundError as err:
            raise FileNotFoundError(
                f"Cannot upload the matrix to Clustergrammer: file '{filename}' "
                "does not exist. Check the path passed as `filename`."
            ) from err
        with file_obj:
            response = _post_matrix(clustergrammer_url, {"file": file_obj}, timeout)
    link = response.text
    return link


def _post_matrix(url: str, files: dict, timeout: float) -> requests.Response:
    try:
        response = requests.post(url, files=files, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as err:
        raise RuntimeError(
            f"Uploading the matrix to Clustergrammer at {url} failed: {err}. "
            "Check your network connection and that the service is available, "
            "then try again."
        ) from err
    return response
