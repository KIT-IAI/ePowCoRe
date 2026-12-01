from epowcore.power_factory.from_gdf.components.slot_mapping import get_slot_index


class FakeSlot:
    def __init__(self, filtmod: str):
        self.filtmod = filtmod

    def GetAttribute(self, name: str):
        if name == "filtmod":
            return self.filtmod

        raise AttributeError(name)


def test_generator_controller_slots_are_found_dynamically():
    # Deliberately use a non-standard order.
    #
    # This proves that controller assignment does not depend on fixed
    # positions inside pblk/pelm.
    pblk = [
        FakeSlot("Measurement"),
        FakeSlot("ElmPss"),
        FakeSlot("ElmSym"),
        FakeSlot("OEL"),
        FakeSlot("ElmGov"),
        FakeSlot("ElmAvr"),
    ]

    assert get_slot_index(
        pblk,
        ["ElmSym"],
        "test-frame",
    ) == 2

    assert get_slot_index(
        pblk,
        ["ElmAvr", "ElmVco"],
        "test-frame",
    ) == 5

    assert get_slot_index(
        pblk,
        ["ElmGov", "ElmPcu"],
        "test-frame",
    ) == 4

    assert get_slot_index(
        pblk,
        ["ElmPss"],
        "test-frame",
    ) == 1