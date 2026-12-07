builtin.module {
  "inet.graph"() ({
    %0 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 0 : i64} : () -> !inet.agent_ref
    %1 = "inet.port"(%0) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %2 = "inet.port"(%0) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %3 = "inet.port"(%0) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %4 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 1 : i64} : () -> !inet.agent_ref
    %5 = "inet.port"(%4) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %6 = "inet.port"(%4) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %7 = "inet.port"(%4) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %8 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 2 : i64} : () -> !inet.agent_ref
    %9 = "inet.port"(%8) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %10 = "inet.port"(%8) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %11 = "inet.port"(%8) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %12 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 3 : i64} : () -> !inet.agent_ref
    %13 = "inet.port"(%12) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %14 = "inet.port"(%12) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %15 = "inet.port"(%12) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %16 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 4 : i64} : () -> !inet.agent_ref
    %17 = "inet.port"(%16) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %18 = "inet.port"(%16) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %19 = "inet.port"(%16) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %20 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 5 : i64} : () -> !inet.agent_ref
    %21 = "inet.port"(%20) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %22 = "inet.port"(%20) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %23 = "inet.port"(%20) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %24 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 6 : i64} : () -> !inet.agent_ref
    %25 = "inet.port"(%24) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %26 = "inet.port"(%24) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %27 = "inet.port"(%24) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %28 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 7 : i64} : () -> !inet.agent_ref
    %29 = "inet.port"(%28) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %30 = "inet.port"(%28) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %31 = "inet.port"(%28) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %32 = "inet.boundary"() {label = "x000"} : () -> !inet.endpoint
    %33 = "inet.boundary"() {label = "x001"} : () -> !inet.endpoint
    %34 = "inet.boundary"() {label = "x002"} : () -> !inet.endpoint
    %35 = "inet.boundary"() {label = "x003"} : () -> !inet.endpoint
    %36 = "inet.boundary"() {label = "x004"} : () -> !inet.endpoint
    %37 = "inet.boundary"() {label = "x005"} : () -> !inet.endpoint
    %38 = "inet.boundary"() {label = "x006"} : () -> !inet.endpoint
    %39 = "inet.boundary"() {label = "x007"} : () -> !inet.endpoint
    %40 = "inet.boundary"() {label = "x008"} : () -> !inet.endpoint
    %41 = "inet.boundary"() {label = "x009"} : () -> !inet.endpoint
    %42 = "inet.boundary"() {label = "x010"} : () -> !inet.endpoint
    %43 = "inet.boundary"() {label = "x011"} : () -> !inet.endpoint
    %44 = "inet.boundary"() {label = "x012"} : () -> !inet.endpoint
    %45 = "inet.boundary"() {label = "x013"} : () -> !inet.endpoint
    %46 = "inet.boundary"() {label = "x014"} : () -> !inet.endpoint
    %47 = "inet.boundary"() {label = "x015"} : () -> !inet.endpoint
    "inet.wire"(%1, %17) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%5, %21) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%9, %25) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%13, %29) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%32, %2) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%33, %3) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%34, %18) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%35, %19) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%36, %6) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%37, %7) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%38, %22) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%39, %23) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%40, %10) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%41, %11) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%42, %26) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%43, %27) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%44, %14) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%45, %15) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%46, %30) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%47, %31) : (!inet.endpoint, !inet.endpoint) -> ()
    %48 = "inet.rule"() {kind = "gg"} : () -> !inet.rule_ref
    %49 = "inet.rule"() {kind = "dd"} : () -> !inet.rule_ref
    %50 = "inet.rule"() {kind = "ee"} : () -> !inet.rule_ref
    %51 = "inet.rule"() {kind = "ge"} : () -> !inet.rule_ref
    %52 = "inet.rule"() {kind = "de"} : () -> !inet.rule_ref
    %53 = "inet.rule"() {kind = "gd"} : () -> !inet.rule_ref
    %54 = "inet.active_pair"(%48, %0, %16) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %55 = "inet.active_pair"(%48, %4, %20) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %56 = "inet.active_pair"(%48, %8, %24) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %57 = "inet.active_pair"(%48, %12, %28) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    "inet.batch"(%54, %55, %56, %57) : (!inet.pair_ref, !inet.pair_ref, !inet.pair_ref, !inet.pair_ref) -> ()
  }) {loops = 0 : i64} : () -> ()
}