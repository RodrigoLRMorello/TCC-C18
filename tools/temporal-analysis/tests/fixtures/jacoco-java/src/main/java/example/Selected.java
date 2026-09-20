package example;

public final class Selected {
    private Selected() {
    }

    public static int choose(boolean enabled) {
        if (enabled) {
            return 7;
        }
        return 0;
    }

    static final class Inner {
        private Inner() {
        }

        static int twice(int value) {
            return value * 2;
        }
    }
}
