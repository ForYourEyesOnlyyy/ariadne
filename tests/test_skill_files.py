"""The design's size limits and cross-references, checked mechanically."""

import glob
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "ariadne")


def lines(path):
    with open(path) as f:
        return f.read().splitlines()


class SkillFilesCase(unittest.TestCase):
    def test_main_skill_file_stays_small(self):
        self.assertLessEqual(len(lines(os.path.join(SKILL, "SKILL.md"))), 250)

    def test_role_prompts_stay_small(self):
        prompts = glob.glob(os.path.join(SKILL, "prompts", "*.md"))
        self.assertEqual(len(prompts), 5)
        for path in prompts:
            self.assertLessEqual(len(lines(path)), 80, path)

    def test_every_referenced_file_exists(self):
        for path in glob.glob(os.path.join(ROOT, "skills", "*", "*.md")) + glob.glob(os.path.join(SKILL, "references", "*.md")):
            for rel in re.findall(r"`(?:SKILL/)?((?:references|prompts|scripts)/[\w.-]+)`", "\n".join(lines(path))):
                self.assertTrue(os.path.exists(os.path.join(SKILL, rel)), "{} mentions {}".format(path, rel))

    def test_every_role_has_an_agent_and_a_prompt(self):
        for role in ("scout", "executor", "checker", "verifier", "reviewer"):
            self.assertTrue(os.path.exists(os.path.join(SKILL, "prompts", role + ".md")))
            agent = "\n".join(lines(os.path.join(ROOT, "agents", "ariadne-{}.md".format(role))))
            self.assertIn("name: ariadne-" + role, agent)

    def test_model_tiers(self):
        expected = {"scout": "haiku", "executor": "sonnet", "checker": "sonnet",
                    "verifier": "inherit", "reviewer": "inherit"}
        for role, model in expected.items():
            agent = lines(os.path.join(ROOT, "agents", "ariadne-{}.md".format(role)))
            self.assertIn("model: " + model, agent, role)

    def test_frontmatter_is_plain_yaml(self):
        """One `key: value` per line, with no value a YAML parser would refuse or cut short.
        The installers copy these values unquoted, so quoting one is no way out."""
        files = glob.glob(os.path.join(ROOT, "agents", "*.md")) + glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md"))
        self.assertEqual(len(files), 7)
        for path in files:
            text = lines(path)
            self.assertEqual(text[0], "---", path)
            fields = {}
            for line in text[1:text.index("---", 1)]:
                m = re.match(r"([a-z][\w-]*): (\S.*)$", line)
                self.assertTrue(m, "{}: {}".format(path, line))
                key, value = m.groups()
                self.assertNotIn(key, fields, path)
                fields[key] = value
                self.assertNotRegex(value, r":\s|:$|\s#", "{}: reword {}".format(path, key))
                self.assertNotRegex(value, r"^[\[\]{}&*!|>'\"%@`,#]|^[-?:]\s", "{}: reword {}".format(path, key))
            self.assertTrue(fields.get("name") and fields.get("description"), path)

    def test_no_fenced_code_in_the_note_template(self):
        note = lines(os.path.join(SKILL, "references", "note.md"))
        self.assertFalse([l for l in note if l.strip().startswith("```")])


if __name__ == "__main__":
    unittest.main()
