"""Synthetic constructors only; these fixtures never establish qualification."""

from __future__ import annotations

from xml.etree import ElementTree
from support.paths import COMPONENT, FIXTURES, REPOSITORY_ROOT


MATH = "org.pitest.mutationtest.engine.gregor.mutators.MathMutator"

BOUNDARY = "org.pitest.mutationtest.engine.gregor.mutators.ConditionalsBoundaryMutator"

NEGATE = "org.pitest.mutationtest.engine.gregor.mutators.NegateConditionalsMutator"

MAPPING = {"src/a/Foo.java": ("a.Foo", "a.Foo$Inner"),
           "src/a/Foobar.java": ("a.Foobar",), "src/b/Foo.java": ("b.Foo",)}

def mutation_xml(operator=MATH, name="a.Foo", index=1, status="KILLED", description="native change"):
    element = ElementTree.Element("mutation", status=status, detected="true", numberOfTestsRun="1")
    for field, text in (("sourceFile", "Foo.java"), ("mutatedClass", name),
                        ("mutatedMethod", "value"), ("methodDescription", "(I)I"),
                        ("lineNumber", "3"), ("mutator", operator),
                        ("killingTest", "tests.FooTest"), ("description", description)):
        ElementTree.SubElement(element, field).text = text
    for field, child, value in (("indexes", "index", index), ("blocks", "block", 0)):
        ElementTree.SubElement(ElementTree.SubElement(element, field), child).text = str(value)
    return element
