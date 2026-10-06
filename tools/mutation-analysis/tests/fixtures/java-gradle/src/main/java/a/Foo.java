package a;

public class Foo {
    public static int choose(int value) {
        if (value < 3) {
            return value + 2;
        }
        if (value == 3) {
            return value - 1;
        }
        return value * 2;
    }

    public static int arithmetic(int left, int right) {
        return (left / right) + (left % right) + (left & right)
            + (left | right) + (left ^ right) + (left << right)
            + (left >> right) + (left >>> right);
    }

    public static class Inner {
        public int value(int input) {
            return input - 1;
        }
    }
}
