package tests;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductionTest {
    @Test
    void coversComparisonsConditionsAndArithmetic() {
        assertEquals(4, a.Foo.choose(2));
        assertEquals(2, a.Foo.choose(3));
        assertEquals(8, a.Foo.choose(4));
        assertEquals(60, a.Foo.arithmetic(8, 2));
        assertEquals(3, new a.Foo.Inner().value(4));
        assertEquals(6, a.Foo.increment(5));
        assertEquals(-5, a.Foo.negate(5));
        assertEquals(true, a.Foo.positive(5));
        assertEquals(false, a.Foo.positive(-5));
        assertEquals(true, a.Foo.literal());
        assertEquals("fixture", a.Foo.text());
        assertEquals("value", a.Foo.identity("value"));
        assertEquals(7, a.Foo.effect(7));
    }

    @Test
    void keepsOtherProductionAndTestsAvailable() {
        assertEquals(12, new a.Foobar().value(2));
        assertEquals(22, new b.Foo().value(2));
    }
}
