from mahgetgrs_import.lib.hashes import sha1_b32_bytes, to_b32


def test_wayback_form():
    # December 3: an old hex SHA-1 and the Wayback Machine's base32 for the same GR (202010061449315607)
    assert to_b32("75DA83B771F21CB2A6F6D0C44AE8043F9AAF6E73") == "OXNIHN3R6IOLFJXW2DCEV2AEH6NK63TT"
    assert to_b32("OXNIHN3R6IOLFJXW2DCEV2AEH6NK63TT") == "OXNIHN3R6IOLFJXW2DCEV2AEH6NK63TT"
    assert to_b32("not a hash") is None
    assert len(sha1_b32_bytes(b"%PDF-1.4")) == 32
