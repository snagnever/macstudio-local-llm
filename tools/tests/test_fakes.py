import subprocess

import pytest
from fakes import fake


def test_two_tests_with_the_same_program_use_one_file(tmp_path):
    first, second, other = tmp_path / "a", tmp_path / "b", tmp_path / "c"
    fake(first, "#!/bin/sh\necho same\n")
    fake(second, "#!/bin/sh\necho same\n")
    fake(other, "#!/bin/sh\necho other\n")
    assert first.samefile(second) and not first.samefile(other)
    assert subprocess.run([second], capture_output=True, text=True).stdout == "same\n"


def test_a_test_cannot_change_the_program_of_another_test(tmp_path):
    fake(tmp_path / "a", "#!/bin/sh\necho same\n")
    with pytest.raises(PermissionError):
        (tmp_path / "a").write_text("changed")
    with pytest.raises(FileExistsError):
        fake(tmp_path / "a", "#!/bin/sh\necho other\n")
