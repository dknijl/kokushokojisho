import unittest
from kokusho_etl.cli import parser
from kokusho_etl.langextract.config import from_environment


class ExtractionCliTests(unittest.TestCase):
    def test_operator_can_prepare_independent_gold_and_evaluate_a_run(self):
        for action, options in [('gold-template', ['--output', '/tmp/gold.json']),
                                ('evaluate', ['--gold', '/tmp/gold.json'])]:
            try:
                args = parser().parse_args(['lx', action, '--run', 'a' * 64, *options])
            except SystemExit:
                self.fail('The operator CLI lacks independent extraction evaluation')
            self.assertEqual(args.lx_action, action)

    def test_validated_run_can_be_imported_without_model_credentials(self):
        try:
            args = parser().parse_args(['lx', 'import', '--run', 'a' * 64, '--publish', '--dry-run'])
        except SystemExit:
            self.fail('The operator CLI lacks the validated-run import command')
        self.assertEqual(args.lx_action, 'import')
        self.assertTrue(args.dry_run)
        self.assertTrue(args.publish)
        self.assertEqual(args.run, 'a' * 64)

    def test_operator_can_select_source_and_resume_without_changing_legacy_cli(self):
        args = parser().parse_args(['lx', 'extract', '--dictionary', 'jirin',
            '--volume', '1907', '--page', '50-51', '--provider', 'openai',
            '--model', 'operator-selected-model', '--workers', '2', '--passes', '2',
            '--resume', '--dry-run', '--limit', '1'])
        self.assertEqual(args.dictionary, 'jirin')
        self.assertEqual(args.page, [50, 51])
        self.assertTrue(args.resume and args.dry_run)
        self.assertEqual(args.workers, 2)
        legacy = parser().parse_args(['extract', '--source', 'ndl', '--id', '992954',
                                     '--parser', 'genkai', '--pages', '71'])
        self.assertEqual(legacy.pages, [71])

    def test_empty_compose_endpoint_uses_provider_default(self):
        args = parser().parse_args(['lx', 'extract', '--dictionary', 'jirin', '--model', 'configured-model'])
        settings = from_environment(args, {'LX_PROVIDER': '', 'LX_BASE_URL': '', 'LX_WORKERS': ''})
        self.assertEqual(settings.provider, 'openai')
        self.assertIsNone(settings.base_url)
        self.assertEqual(settings.workers, 2)
