builtin.module {
  "inet.graph"() ({
    %0 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 16 : i64} : () -> !inet.agent_ref
    %1 = "inet.port"(%0) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %2 = "inet.port"(%0) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %3 = "inet.port"(%0) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %4 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 17 : i64} : () -> !inet.agent_ref
    %5 = "inet.port"(%4) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %6 = "inet.port"(%4) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %7 = "inet.port"(%4) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %8 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 18 : i64} : () -> !inet.agent_ref
    %9 = "inet.port"(%8) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %10 = "inet.port"(%8) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %11 = "inet.port"(%8) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %12 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 19 : i64} : () -> !inet.agent_ref
    %13 = "inet.port"(%12) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %14 = "inet.port"(%12) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %15 = "inet.port"(%12) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %16 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 20 : i64} : () -> !inet.agent_ref
    %17 = "inet.port"(%16) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %18 = "inet.port"(%16) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %19 = "inet.port"(%16) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %20 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 21 : i64} : () -> !inet.agent_ref
    %21 = "inet.port"(%20) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %22 = "inet.port"(%20) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %23 = "inet.port"(%20) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %24 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 22 : i64} : () -> !inet.agent_ref
    %25 = "inet.port"(%24) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %26 = "inet.port"(%24) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %27 = "inet.port"(%24) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %28 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 23 : i64} : () -> !inet.agent_ref
    %29 = "inet.port"(%28) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %30 = "inet.port"(%28) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %31 = "inet.port"(%28) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %32 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 24 : i64} : () -> !inet.agent_ref
    %33 = "inet.port"(%32) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %34 = "inet.port"(%32) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %35 = "inet.port"(%32) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %36 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 25 : i64} : () -> !inet.agent_ref
    %37 = "inet.port"(%36) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %38 = "inet.port"(%36) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %39 = "inet.port"(%36) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %40 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 26 : i64} : () -> !inet.agent_ref
    %41 = "inet.port"(%40) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %42 = "inet.port"(%40) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %43 = "inet.port"(%40) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %44 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 27 : i64} : () -> !inet.agent_ref
    %45 = "inet.port"(%44) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %46 = "inet.port"(%44) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %47 = "inet.port"(%44) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %48 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 28 : i64} : () -> !inet.agent_ref
    %49 = "inet.port"(%48) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %50 = "inet.port"(%48) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %51 = "inet.port"(%48) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %52 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 29 : i64} : () -> !inet.agent_ref
    %53 = "inet.port"(%52) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %54 = "inet.port"(%52) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %55 = "inet.port"(%52) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %56 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 30 : i64} : () -> !inet.agent_ref
    %57 = "inet.port"(%56) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %58 = "inet.port"(%56) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %59 = "inet.port"(%56) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %60 = "inet.agent"() {symbol = "Gamma", arity = 2 : i64, source_id = 31 : i64} : () -> !inet.agent_ref
    %61 = "inet.port"(%60) {index = 0 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %62 = "inet.port"(%60) {index = 1 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %63 = "inet.port"(%60) {index = 2 : i64} : (!inet.agent_ref) -> !inet.endpoint
    %64 = "inet.boundary"() {label = "x000"} : () -> !inet.endpoint
    %65 = "inet.boundary"() {label = "x001"} : () -> !inet.endpoint
    %66 = "inet.boundary"() {label = "x002"} : () -> !inet.endpoint
    %67 = "inet.boundary"() {label = "x003"} : () -> !inet.endpoint
    %68 = "inet.boundary"() {label = "x004"} : () -> !inet.endpoint
    %69 = "inet.boundary"() {label = "x005"} : () -> !inet.endpoint
    %70 = "inet.boundary"() {label = "x006"} : () -> !inet.endpoint
    %71 = "inet.boundary"() {label = "x007"} : () -> !inet.endpoint
    %72 = "inet.boundary"() {label = "x008"} : () -> !inet.endpoint
    %73 = "inet.boundary"() {label = "x009"} : () -> !inet.endpoint
    %74 = "inet.boundary"() {label = "x010"} : () -> !inet.endpoint
    %75 = "inet.boundary"() {label = "x011"} : () -> !inet.endpoint
    %76 = "inet.boundary"() {label = "x012"} : () -> !inet.endpoint
    %77 = "inet.boundary"() {label = "x013"} : () -> !inet.endpoint
    %78 = "inet.boundary"() {label = "x014"} : () -> !inet.endpoint
    %79 = "inet.boundary"() {label = "x015"} : () -> !inet.endpoint
    %80 = "inet.boundary"() {label = "x016"} : () -> !inet.endpoint
    %81 = "inet.boundary"() {label = "x017"} : () -> !inet.endpoint
    %82 = "inet.boundary"() {label = "x018"} : () -> !inet.endpoint
    %83 = "inet.boundary"() {label = "x019"} : () -> !inet.endpoint
    %84 = "inet.boundary"() {label = "x020"} : () -> !inet.endpoint
    %85 = "inet.boundary"() {label = "x021"} : () -> !inet.endpoint
    %86 = "inet.boundary"() {label = "x022"} : () -> !inet.endpoint
    %87 = "inet.boundary"() {label = "x023"} : () -> !inet.endpoint
    %88 = "inet.boundary"() {label = "x024"} : () -> !inet.endpoint
    %89 = "inet.boundary"() {label = "x025"} : () -> !inet.endpoint
    %90 = "inet.boundary"() {label = "x026"} : () -> !inet.endpoint
    %91 = "inet.boundary"() {label = "x027"} : () -> !inet.endpoint
    %92 = "inet.boundary"() {label = "x028"} : () -> !inet.endpoint
    %93 = "inet.boundary"() {label = "x029"} : () -> !inet.endpoint
    %94 = "inet.boundary"() {label = "x030"} : () -> !inet.endpoint
    %95 = "inet.boundary"() {label = "x031"} : () -> !inet.endpoint
    "inet.wire"(%1, %33) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%5, %37) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%9, %41) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%13, %45) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%17, %49) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%21, %53) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%25, %57) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%29, %61) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%67, %2) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%68, %3) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%69, %34) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%70, %35) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%71, %6) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%72, %7) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%73, %38) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%74, %39) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%75, %10) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%76, %11) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%77, %42) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%78, %43) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%79, %14) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%80, %15) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%81, %46) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%82, %47) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%83, %18) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%84, %19) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%85, %50) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%86, %51) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%87, %22) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%88, %23) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%89, %54) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%90, %55) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%91, %26) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%92, %27) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%93, %58) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%94, %59) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%95, %30) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%64, %31) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%65, %62) : (!inet.endpoint, !inet.endpoint) -> ()
    "inet.wire"(%66, %63) : (!inet.endpoint, !inet.endpoint) -> ()
    %96 = "inet.rule"() {kind = "gg"} : () -> !inet.rule_ref
    %97 = "inet.rule"() {kind = "dd"} : () -> !inet.rule_ref
    %98 = "inet.rule"() {kind = "ee"} : () -> !inet.rule_ref
    %99 = "inet.rule"() {kind = "ge"} : () -> !inet.rule_ref
    %100 = "inet.rule"() {kind = "de"} : () -> !inet.rule_ref
    %101 = "inet.rule"() {kind = "gd"} : () -> !inet.rule_ref
    %102 = "inet.active_pair"(%96, %0, %32) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %103 = "inet.active_pair"(%96, %4, %36) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %104 = "inet.active_pair"(%96, %8, %40) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %105 = "inet.active_pair"(%96, %12, %44) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %106 = "inet.active_pair"(%96, %16, %48) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %107 = "inet.active_pair"(%96, %20, %52) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %108 = "inet.active_pair"(%96, %24, %56) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    %109 = "inet.active_pair"(%96, %28, %60) : (!inet.rule_ref, !inet.agent_ref, !inet.agent_ref) -> !inet.pair_ref
    "inet.batch"(%102, %109, %104, %106, %107, %103, %108, %105) : (!inet.pair_ref, !inet.pair_ref, !inet.pair_ref, !inet.pair_ref, !inet.pair_ref, !inet.pair_ref, !inet.pair_ref, !inet.pair_ref) -> ()
  }) {loops = 0 : i64} : () -> ()
}