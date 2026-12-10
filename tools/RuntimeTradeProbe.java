import com.sun.jdi.ClassType;
import com.sun.jdi.VirtualMachine;
import com.sun.jdi.Bootstrap;
import com.sun.jdi.VMDisconnectedException;
import com.sun.jdi.ObjectReference;
import com.sun.jdi.event.BreakpointEvent;
import com.sun.jdi.request.EventRequest;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

class RuntimeTradeProbe {
    public static void main(String[] arguments) throws Exception {
        var connector = Bootstrap.virtualMachineManager().attachingConnectors().stream()
            .filter(item -> item.name().equals("com.sun.jdi.SocketAttach")).findFirst().orElseThrow();
        var options = connector.defaultArguments();
        options.get("hostname").setValue("127.0.0.1");
        options.get("port").setValue(arguments[0]);
        options.get("timeout").setValue("10000");
        VirtualMachine vm = connector.attach(options);
        try {
            var villager = (ClassType) vm.classesByName("net.minecraft.world.entity.npc.villager.Villager").getFirst();
            var save = villager.methodsByName("addAdditionalSaveData", "(Lnet/minecraft/world/level/storage/ValueOutput;)V")
                .getFirst();
            var offers = villager.concreteMethodByName("getOffers", "()Lnet/minecraft/world/item/trading/MerchantOffers;");
            var breakpoint = vm.eventRequestManager().createBreakpointRequest(save.location());
            breakpoint.setSuspendPolicy(EventRequest.SUSPEND_EVENT_THREAD);
            breakpoint.enable();
            Files.writeString(Path.of(arguments[1]), "ready");
            // A freshly summoned villager generates its offers lazily. Trigger the vanilla
            // generation method on its own server thread when the console reads its data.
            while (true) {
                var events = vm.eventQueue().remove(45000);
                if (events == null) break;
                try {
                    for (var event : events) {
                        if (event instanceof BreakpointEvent hit) {
                            breakpoint.disable();
                            try {
                                var entity = hit.thread().frame(0).thisObject();
                                entity.invokeMethod(hit.thread(), offers, List.of(), ObjectReference.INVOKE_SINGLE_THREADED);
                            } finally {
                                breakpoint.enable();
                            }
                        }
                    }
                } finally {
                    events.resume();
                }
            }
        } catch (VMDisconnectedException ignored) {
            // The server was shut down by the test runner.
        } finally {
            try {
                vm.dispose();
            } catch (VMDisconnectedException ignored) {
                // The server has already stopped.
            }
        }
    }
}
