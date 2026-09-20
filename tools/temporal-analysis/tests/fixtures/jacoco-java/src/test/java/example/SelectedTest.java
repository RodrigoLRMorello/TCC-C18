package example;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class SelectedTest {
    @Test
    void coversOnlyTheTrueBranchAndTheInnerClass() {
        assertEquals(7, Selected.choose(true));
        assertEquals(8, Selected.Inner.twice(4));
    }
}
