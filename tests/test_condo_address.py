import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import main  # noqa: E402


class TestBuildCondoAddress(unittest.TestCase):
    BASE = "Av. das Américas, 15000"

    def test_apartment_with_block_and_unit(self) -> None:
        self.assertEqual(
            main._build_condo_address(self.BASE, "2", "301"),
            "Av. das Américas, 15000 - Bloco 2, Apto 301",
        )

    def test_apartment_with_existing_prefixes(self) -> None:
        self.assertEqual(
            main._build_condo_address(self.BASE, "Bloco B", "Cobertura 1"),
            "Av. das Américas, 15000 - Bloco B, Cobertura 1",
        )

    def test_apartment_empty_complements(self) -> None:
        self.assertEqual(main._build_condo_address(self.BASE, "", ""), self.BASE)

    def test_house_with_plain_number(self) -> None:
        self.assertEqual(
            main._build_condo_address(self.BASE, apartment="15", tipologia="Casa"),
            "Av. das Américas, 15000 - Casa 15",
        )

    def test_house_with_alphanumeric_number(self) -> None:
        self.assertEqual(
            main._build_condo_address(self.BASE, apartment="15A", tipologia="Casa"),
            "Av. das Américas, 15000 - Casa 15A",
        )

    def test_house_with_explicit_prefix(self) -> None:
        self.assertEqual(
            main._build_condo_address(self.BASE, apartment="Casa 15", tipologia="Casa"),
            "Av. das Américas, 15000 - Casa 15",
        )
        self.assertEqual(
            main._build_condo_address(self.BASE, apartment="Lote 12", tipologia="Casa"),
            "Av. das Américas, 15000 - Lote 12",
        )
        self.assertEqual(
            main._build_condo_address(self.BASE, apartment="Quadra 3, Lote 7", tipologia="Casa"),
            "Av. das Américas, 15000 - Quadra 3, Lote 7",
        )

    def test_house_with_internal_street_address(self) -> None:
        self.assertEqual(
            main._build_condo_address(self.BASE, apartment="Rua das Acácias, 120", tipologia="Casa"),
            "Av. das Américas, 15000 - Rua das Acácias, 120",
        )
        self.assertEqual(
            main._build_condo_address(self.BASE, apartment="Av. Central, 45", tipologia="Casa"),
            "Av. das Américas, 15000 - Av. Central, 45",
        )
        self.assertEqual(
            main._build_condo_address(
                self.BASE, apartment="Boulevard das Palmeiras, 30", tipologia="Casa"
            ),
            "Av. das Américas, 15000 - Boulevard das Palmeiras, 30",
        )

    def test_house_empty_complement(self) -> None:
        self.assertEqual(
            main._build_condo_address(self.BASE, apartment="", tipologia="Casa"),
            self.BASE,
        )


class TestResolvePropertyLocation(unittest.TestCase):
    @patch("main.info")
    @patch("main.prompt")
    @patch("main.get_neighborhood_name", return_value="Recreio dos Bandeirantes")
    @patch(
        "main.get_condo",
        return_value={"nome": "Alphaville", "endereco": "Av. das Américas, 15000", "bairroid": 7},
    )
    def test_house_in_condo_skips_block_prompt(
        self,
        _mock_condo,
        _mock_neighborhood,
        mock_prompt,
        _mock_info,
    ) -> None:
        mock_prompt.return_value = "Rua dos Ipês, 42"
        neighborhood_id, address = main._resolve_property_location(10, tipologia="Casa")

        self.assertEqual(neighborhood_id, 7)
        self.assertEqual(address, "Av. das Américas, 15000 - Rua dos Ipês, 42")
        mock_prompt.assert_called_once_with("Número da casa ou endereço interno (Enter para pular)")

    @patch("main.info")
    @patch("main.prompt")
    @patch("main.get_neighborhood_name", return_value="Barra da Tijuca")
    @patch(
        "main.get_condo",
        return_value={"nome": "Península", "endereco": "Av. dos Flamboyants, 500", "bairroid": 3},
    )
    def test_apartment_in_condo_prompts_block_and_unit(
        self,
        _mock_condo,
        _mock_neighborhood,
        mock_prompt,
        _mock_info,
    ) -> None:
        mock_prompt.side_effect = ["1", "802"]
        neighborhood_id, address = main._resolve_property_location(5, tipologia="Apartamento")

        self.assertEqual(neighborhood_id, 3)
        self.assertEqual(address, "Av. dos Flamboyants, 500 - Bloco 1, Apto 802")
        self.assertEqual(mock_prompt.call_count, 2)

    @patch("main.get_condo", return_value=None)
    def test_unknown_condo_raises_lookup_error(self, _mock_condo) -> None:
        with self.assertRaises(LookupError):
            main._resolve_property_location(999, tipologia="Casa")


if __name__ == "__main__":
    unittest.main()
