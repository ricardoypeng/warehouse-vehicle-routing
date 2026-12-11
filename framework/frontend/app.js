'use strict';
const $=id=>document.getElementById(id);
const colors=['#247b91','#bc7750','#6a80b8','#aa9240','#6d9c7e','#a2638c','#4d94a9','#b88b55'];
const I18N={
  en:{
    page_title:'Warehouse Vehicle Routing',
    title:'Warehouse Vehicle Routing',
    subtitle:'Shelves, access points, movement plans, and empty / loaded states.',
    checking_algorithms:'Checking algorithms…',
    startup_failed:'Startup check failed',
    discovering_algorithms:'Discovering and checking algorithms.',
    sim_config:'Simulation Config',
    assignment_label:'Assignment',
    planning_label:'Planning',
    algo_params_aria:'Algorithm parameters',
    algo_params:'Algorithm Parameters',
    algo_params_hint:'Shows configurable parameters for the selected algorithms. Click "Apply / Reset" to take effect.',
    reset_params:'Restore Default Parameters',
    vehicles:'Vehicles',
    tasks:'Tasks',
    seed:'Seed',
    device:'Compute Backend',
    device_cpu:'CPU',
    device_auto:'Auto',
    device_cuda:'CUDA (CPU fallback)',
    layout_extra:'Layout, Service & Release',
    rows:'Shelf rows',
    columns:'Groups per row',
    shelf_length:'Shelf length',
    shelf_depth:'Shelf depth',
    service_ticks:'Service ticks',
    release_interval:'Release interval',
    dispatch_interval:'Dispatch interval',
    apply_reset:'Apply / Reset',
    run_controls:'Run Controls',
    play_start:'Start',
    play_pause:'Pause',
    step_once:'Step +1',
    requests_per_sec:'Requests per second',
    rate_slider_aria:'Requests per second slider',
    rate_value_aria:'Requests per second value',
    rate_unit:'req/s',
    ticks_per_step:'Ticks per step',
    run_hint:'Single step always advances 1 tick; continuous run supports batching. Backend does not advance while paused.',
    full_json:'Full JSON Config',
    full_json_aria:'Full JSON configuration',
    apply_json:'Apply JSON',
    metric_tick:'Tick',
    metric_completed:'Completed',
    metric_wait:'Total Wait',
    metric_on_road:'Loaded / On Map',
    map_title:'Warehouse Map',
    show_lanes:'Lane directions',
    show_access:'Access points',
    show_routes:'Routes',
    all_routes:'All routes',
    map_aria:'Click shelves, access points, vehicles, or roads to inspect movement plans and cargo states',
    legend_shelf:'Shelf',
    legend_access:'Access point',
    legend_route:'Movement plan',
    legend_loaded:'Loaded',
    legend_empty:'Empty',
    legend_wait:'Waiting',
    legend_pd:'P: Pickup (green) / D: Dropoff (orange)',
    parking_aria:'Parking areas',
    selection_title:'Selection Details',
    clear_selection:'Clear',
    selection_empty:'Click a vehicle, task, access point, or shelf to inspect details.',
    fleet_title:'Vehicles & Routes',
    th_vehicle:'Vehicle',
    th_location:'Location',
    th_phase:'Phase',
    th_cargo:'Cargo',
    th_plan:'Remaining Plan',
    th_wait:'Wait',
    th_distance:'Distance',
    th_done:'Done',
    fleet_controls_aria:'Vehicle list display options',
    list_collapse:'Collapse',
    list_more:'Show more',
    list_all:'Show all',
    tasks_title:'Shared Task List',
    task_filter_aria:'Filter task state',
    filter_all:'All tasks',
    filter_pending:'Pending',
    filter_assigned:'Assigned',
    filter_scheduled:'Scheduled',
    filter_completed:'Completed',
    th_task:'Task',
    th_pickup:'Pickup',
    th_dropoff:'Dropoff',
    th_state:'State',
    th_car:'Vehicle',
    th_progress:'Cargo Progress',
    th_release:'Release',
    th_assigned:'Assigned',
    th_completed:'Completed',
    task_controls_aria:'Task list display options',
    roads_title:'One-Way Road Stats',
    th_road:'Road',
    th_dir:'Direction',
    th_cap:'Capacity',
    th_occ:'Avg Occupancy',
    th_blocked_ticks:'Blocked Ticks',
    th_blocked_ratio:'Blocked Ratio',
    activity_title:'Activity Log',
    waiting_start:'Waiting to start.',
    lang_aria:'Switch language to Chinese',
    waiting_catalog:'Waiting for algorithm catalog.',
    no_params:'No configurable parameters for this algorithm.',
    default_prefix:'Default',
    active_prefix:'Active',
    not_applied:'Not applied',
    param_report_title:'Parameter adjustments',
    param_applied_ok:'Parameters applied as shown below.',
    param_ignored:'Unknown parameter ignored',
    param_defaults:eff=>`Restored all defaults ${eff}`,
    param_default:eff=>`Used default ${eff}`,
    timeout_error:sec=>`Request timed out (${sec}s). The operation may still be running on the server; reconnect to check progress.`,
    stalled:(ticks,detail)=>`No movement for ${ticks} consecutive ticks; ${detail}`,
    stalled_blocked:'select a vehicle to inspect the blocked reason',
    stalled_planned:'vehicles are executing a planned wait',
    stalled_generic:'select a vehicle to inspect its current status',
    connection_badge:(backend,id)=>`${backend} · World ${id}`,
    fallback_warning:', fell back to CPU',
    msg_finished:w=>`All tasks completed; all vehicles returned${w}`,
    msg_running:w=>`Running · Vehicles following movement plans${w}`,
    msg_paused:w=>`Paused · Vehicles following movement plans${w}`,
    map_summary:(w,h,s,a,scaled)=>`${w} × ${h} cells · ${s} shelves · ${a} access points${scaled?' · Scaled for large map':''}`,
    parking_zone:id=>`${id} Parking`,
    parking_card_title:id=>`${id} Parking`,
    parking_card_counts:(p,q)=>`Parked ${p} · Queued ${q}`,
    parking_card_io:(entry,exit)=>`In ${entry} / Out ${exit}`,
    visible_count:(shown,total)=>`Showing ${shown} / ${total}`,
    fleet_summary:(total,loaded,queued,shown,paged)=>`${total} vehicles · Loaded ${loaded} · Queued ${queued}${paged?` · Showing ${shown} / ${total}`:''}`,
    steps_count:n=>`${n} steps`,
    task_summary:(m,shown,total,paged)=>`Pending ${m.pending_tasks} · Assigned ${m.assigned_tasks} · Scheduled ${m.scheduled_tasks} · Completed ${m.completed_tasks}${paged?` · Showing ${shown} / ${total}`:''}`,
    no_matching_tasks:'No tasks match current filter',
    cell_label:id=>`Cell ${id}`,
    none:'None',
    unassigned:'Unassigned',
    north_side:'North side',
    south_side:'South side',
    junction_or_non_road:'Junction / Non-road',
    list_sep:', ',
    vehicle_title:id=>`Vehicle V${id}`,
    task_title:id=>`Task T${id}`,
    access_title:id=>`Access Point ${id}`,
    shelf_title:id=>`Shelf ${id}`,
    cell_title:id=>`Cell ${id}`,
    road_label:id=>`Road ${id}`,
    road_title:id=>`One-Way Road ${id}`,
    vehicle_loc:loc=>`Location: ${loc}`,
    vehicle_goal:g=>`Current goal: ${g}`,
    vehicle_task:t=>`Current task: ${t}`,
    vehicle_service:s=>`Service remaining: ${s} ticks`,
    vehicle_wait:(w,tw)=>`Consecutive / total wait: ${w} / ${tw} ticks`,
    vehicle_reason:r=>`Reason: ${r}`,
    vehicle_pickup_dropoff:(p,d)=>`Pickup ${p} → Dropoff ${d}`,
    vehicle_plan:n=>`Remaining plan (${n} steps): `,
    vehicle_plan_parked:'Route will be generated after dispatch',
    vehicle_plan_empty:'No remaining movement steps',
    task_pickup:p=>`Pickup: ${p}`,
    task_dropoff:d=>`Dropoff: ${d}`,
    task_vehicle:v=>`Assigned vehicle: ${v}`,
    task_rel_ass:(r,a)=>`Release / Assigned: ${r} / ${a}`,
    task_pd_tick:(p,d)=>`Pickup / Dropoff tick: ${p} / ${d}`,
    task_done_wait:(c,w)=>`Completed: ${c} · Wait ${w} ticks`,
    task_hint:'Green "P" and orange "D" mark pickup and dropoff on the map. Dashed lines show the active vehicle\'s remaining plan.',
    access_detail:(c,id,shelf,side,owner,tasks)=>`Coords ${c} · Cell ${id} · Shelf ${shelf} · ${side}<br>Occupying vehicle: ${owner}<br>Related tasks: ${tasks}<p class="hint">Orange dots mark access positions, not shelf inventory.</p>`,
    shelf_detail:(x,y,w,h)=>`Top-left [${x}, ${y}] · ${w} × ${h} cells<br>${w} access points on both north and south sides. Shelves are non-traversable.<br>Click an orange dot along the shelf to inspect its access ID.`,
    cell_detail:(c,kind,road,owner,neighbors)=>`Coords ${c} · Kind ${kind} · Road ${road}<br>Occupying vehicle: ${owner}<br>Traversable next cells: ${neighbors}`,
    road_detail:(dir,cap,occ,cells,bt,br)=>`Direction ${dir} · Capacity ${cap} vehicles · Avg occupancy ${occ}%<br>Cells: ${cells}<br>Blocked ${bt} ticks / ${br}%`,
    parking_detail:(p,q,entry,exit,cars)=>`Parked ${p} vehicles (${q} queued)<br>Entry ${entry} · Exit ${exit}<br>Parked vehicles: ${cars}`,
    canvas_pickup:'P',
    canvas_dropoff:'D',
    canvas_entry:'In',
    canvas_exit:'Out',
    activity_reuse:'Connected to the primary world, preserving current simulation progress.',
    activity_reset:'Scenario reset. All vehicles parked at NW and dispatch sequentially after assignment.',
    event_assigned:(v,tid)=>`V${v} assigned T${tid}`,
    event_completed:(v,tid)=>`V${v} completed T${tid}`,
    world_failed:reason=>`Current world stopped: ${reason}. Apply configuration to reset.`,
    json_syntax_error:'Invalid JSON syntax',
    json_object_error:'Configuration must be a JSON object',
    missing_algorithm:'No self-test passed algorithm available',
    algo_status:(ok,rej)=>`${ok} passed self-test, ${rej} rejected.`,
    phases:{parked:'Parked',idle:'Idle',to_pickup:'To Pickup',pickup:'Loading',to_dropoff:'To Dropoff',dropoff:'Unloading',returning:'Returning'},
    cargoLabels:{empty:'Empty',loading:'Loading',loaded:'Loaded',unloading:'Unloading',waiting_pickup:'Awaiting Pickup',in_transit:'In Transit',delivered:'Delivered'},
    taskLabels:{scheduled:'Scheduled',pending:'Pending',assigned:'Assigned',completed:'Completed'},
    reasons:{empty_plan:'No movement plan',planned_wait:'Planned wait',node_conflict:'Cell conflict',edge_swap:'Head-on swap blocked',occupied_by_stopped_vehicle:'Ahead vehicle or target cell occupied',dispatch_queue:'Parking dispatch queue'},
    algorithms:{
      fifo:{label:'FIFO',description:'Assign by task release time and vehicle ID'},
      road_greedy:{label:'Road-Distance Greedy',description:'Match by shortest directed road pickup distance'},
      hungarian:{label:'Hungarian',description:'Maximize reachable assignments, then minimize total pickup distance'},
      shortest_path:{label:'Directed Shortest Path',description:'Generate a shortest route only when the plan is empty'},
      traffic_aware:{label:'Traffic-Aware',description:'Replan around occupied cells after sustained waiting'},
      whca_star:{label:'WHCA*',description:'Reserve cells and moves in a rolling space-time window in vehicle priority order'},
      ecbs:{label:'ECBS',description:'Resolve conflicts in a rolling space-time window with two-level focal search'},
      pibt:{label:'PIBT',description:'Coordinate next moves using priority inheritance and backtracking'},
      matrix_routes:{label:'Matrix Routes CPU/CUDA',description:'Score candidate routes with an interchangeable compute backend'},
      passage_time_astar:{label:'Passage-Time + Full-Path Reservation A*',description:'Directional passage-time tracking, inverse-order road reservations across the remaining path, junction entry/exit fees, complete claim scores, and block-triggered replanning'},
      passage_time_next_road:{label:'Passage-Time + Next-Road Reservation A*',description:'Directional passage-time tracking, 1/distance next-road reservation, junction entry/exit fees, complete claim scores, and block-triggered replanning'}
    },
    parameters:{
      whca_star:{
        window:{label:'Planning Window (ticks)',description:'Number of future ticks searched from the current positions, including waits.'},
        max_expansions:{label:'Low-Level Expansion Limit',description:'Shared per-tick search budget. Fall back to PIBT if the window remains unsolved.'}
      },
      ecbs:{
        window:{label:'Planning Window (ticks)',description:'Number of future ticks searched from the current positions, including waits.'},
        max_expansions:{label:'Low-Level Expansion Limit',description:'Shared per-tick search budget. Fall back to PIBT if the window remains unsolved.'},
        weight:{label:'ECBS Cost Factor',description:'Suboptimality bound for the rolling-window model. A value of 1 selects the optimal window cost.'},
        max_conflict_nodes:{label:'Conflict-Tree Expansion Limit',description:'Maximum high-level expansions per tick. Fall back to PIBT if the window remains unsolved.'}
      },
      traffic_aware:{
        replan_wait:{label:'Replan Wait (ticks)',description:'Replan after this many consecutive waiting ticks.'},
        occupancy_penalty:{label:'Occupancy Heuristic Penalty',description:'Added only to the A* heuristic h for cells occupied by other vehicles; g remains pure step count.'}
      },
      matrix_routes:{
        candidate_count:{label:'Candidate Routes',description:'Maximum distinct routes generated per source-goal pair.'},
        replan_wait:{label:'Replan Wait (ticks)',description:'Re-select a route after this many consecutive waiting ticks.'},
        diversity_penalty:{label:'Diversity Penalty',description:'Penalty added to reused cells during candidate generation to encourage diverse routes.'},
        distance_weight:{label:'Distance Weight',description:'Weight per route step in candidate scoring.'},
        occupancy_weight:{label:'Occupancy Weight',description:'Weight per cell occupied by other vehicles in candidate scoring.'}
      },
      passage_time_astar:{
        occupancy_threshold:{label:'Road Occupancy Threshold',description:'Increase edge cost when road occupancy strictly exceeds this threshold.'},
        occupancy_penalty:{label:'Road Occupancy Multiplier',description:'Traversal cost multiplier applied to high-occupancy roads.'},
        road_jam_wait_factor:{label:'Directed-Road Jam Wait Weight',description:'Cost added at a directed road entrance per consecutive jam tick; 0 disables this term.'},
        jam_block_ticks:{label:'Consecutive Jam Threshold',description:'After consecutive jam ticks strictly exceed this value, add jam_block_penalty at the entrance cell (except the goal cell).'},
        jam_block_penalty:{label:'Jam Block Penalty',description:'Extra entrance traversal cost once consecutive jam ticks exceed jam_block_ticks; 0 disables the fixed penalty, which clears automatically when the jam resolves.'},
        reservation_factor:{label:'Road Reservation Factor',description:'Heuristic coefficient for road reservation load, applied only at road entrance cells.'},
        reservation_roads:{label:'Reserved Road Count',description:'Maximum future roads beyond the current road to reserve; 0 reserves all.'},
        reservation_alpha:{label:'Road Order Decay Exponent',description:'Base weight for the k-th future road is 1/(k+bias)^alpha.'},
        reservation_entry_bias:{label:'Road Order Bias',description:'Offset added to road order k to reduce near-term reservation weight.'},
        reservation_rank_decay:{label:'Rank Decay Ratio',description:'Multiplies the k-th future road weight by rho^(k-1); 1 disables decay.'},
        reservation_include_current:{label:'Include Current Road',description:'Whether to include the remaining portion of the current road in reservations.'},
        reservation_current_weight:{label:'Current Road Weight',description:'Weight multiplier for the current road when Include Current Road is enabled.'},
        reservation_cap:{label:'Per-Road Reservation Cap',description:'Maximum reservation load per road after excluding this vehicle. Set to 0 for no cap.'},
        junction_entry_factor:{label:'Junction Entry Reservation Factor',description:'Edge cost multiplier for other vehicles\' reservation load on a junction entry direction; 0 tracks without charging.'},
        junction_exit_factor:{label:'Junction Exit Reservation Factor',description:'Edge cost multiplier for other vehicles\' reservation load on a junction exit direction; 0 tracks without charging.'},
        junction_horizon:{label:'Junction Reservation Horizon',description:'Only count junction entry/exit events within the first N steps of the remaining plan; 0 counts the entire remaining plan.'},
        junction_alpha:{label:'Junction Order Decay',description:'Weight for the k-th junction entry or exit event is 1/k^alpha.'},
        junction_exit_weight:{label:'Junction Exit Load Weight',description:'Multiplier for junction exit reservation load in complete claim scores; only affects same-cell arbitration, 0 disables this feature.'}
      },
      passage_time_next_road:{
        occupancy_threshold:{label:'Road Occupancy Threshold',description:'Increase edge cost when road occupancy strictly exceeds this threshold.'},
        occupancy_penalty:{label:'Road Occupancy Multiplier',description:'Traversal cost multiplier applied to high-occupancy roads.'},
        road_jam_wait_factor:{label:'Directed-Road Jam Wait Weight',description:'Cost added at a directed road entrance per consecutive jam tick; 0 disables this term.'},
        jam_block_ticks:{label:'Consecutive Jam Threshold',description:'After consecutive jam ticks strictly exceed this value, add jam_block_penalty at the entrance cell (except the goal cell).'},
        jam_block_penalty:{label:'Jam Block Penalty',description:'Extra entrance traversal cost once consecutive jam ticks exceed jam_block_ticks; 0 disables the fixed penalty, which clears automatically when the jam resolves.'},
        reservation_factor:{label:'Road Reservation Factor',description:'Heuristic coefficient for road reservation load, applied only at road entrance cells.'},
        junction_entry_factor:{label:'Junction Entry Reservation Factor',description:'Edge cost multiplier for other vehicles\' reservation load on a junction entry direction; 0 tracks without charging.'},
        junction_exit_factor:{label:'Junction Exit Reservation Factor',description:'Edge cost multiplier for other vehicles\' reservation load on a junction exit direction; 0 tracks without charging.'},
        junction_horizon:{label:'Junction Reservation Horizon',description:'Only count junction entry/exit events within the first N steps of the remaining plan; 0 counts the entire remaining plan.'},
        junction_alpha:{label:'Junction Order Decay',description:'Weight for the k-th junction entry or exit event is 1/k^alpha.'},
        junction_exit_weight:{label:'Junction Exit Load Weight',description:'Multiplier for junction exit reservation load in complete claim scores; only affects same-cell arbitration, 0 disables this feature.'}
      }
    }
  },
  zh:{
    page_title:'仓库小车路线规划',
    title:'仓库小车路线规划',
    subtitle:'货架、存取点、移动计划与空载 / 载货状态。',
    checking_algorithms:'正在检查算法…',
    startup_failed:'启动检查失败',
    discovering_algorithms:'正在发现并检查算法接口。',
    sim_config:'仿真配置',
    assignment_label:'任务分配',
    planning_label:'移动规划',
    algo_params_aria:'算法参数配置',
    algo_params:'算法参数',
    algo_params_hint:'显示所选算法的可配置参数。修改后点击“应用配置 / 重置”生效。',
    reset_params:'恢复所选算法默认参数',
    vehicles:'小车数量',
    tasks:'任务数量',
    seed:'随机种子',
    device:'计算后端',
    device_cpu:'CPU',
    device_auto:'自动选择',
    device_cuda:'CUDA（可回退 CPU）',
    layout_extra:'布局、装卸与发布',
    rows:'货架排数',
    columns:'每排组数',
    shelf_length:'货架长度',
    shelf_depth:'货架深度',
    service_ticks:'装卸 tick',
    release_interval:'发布间隔',
    dispatch_interval:'出车间隔',
    apply_reset:'应用配置 / 重置',
    run_controls:'运行控制',
    play_start:'开始运行',
    play_pause:'暂停',
    step_once:'单步 +1',
    requests_per_sec:'每秒请求次数',
    rate_slider_aria:'每秒请求次数滑块',
    rate_value_aria:'每秒请求次数数值',
    rate_unit:'次/秒',
    ticks_per_step:'每次推进 tick 数',
    run_hint:'单步固定推进 1 tick，连续运行可批量推进。暂停后，后端不会自动推进。',
    full_json:'完整 JSON 配置',
    full_json_aria:'完整配置',
    apply_json:'应用 JSON',
    metric_tick:'Tick',
    metric_completed:'完成任务',
    metric_wait:'累计等待',
    metric_on_road:'载货/在场',
    map_title:'仓库地图',
    show_lanes:'车道方向',
    show_access:'存取点',
    show_routes:'路径',
    all_routes:'全车路径',
    map_aria:'可点选货架、存取点、小车与道路，显示车辆移动计划和载货状态',
    legend_shelf:'货架',
    legend_access:'存取点',
    legend_route:'移动计划',
    legend_loaded:'载货',
    legend_empty:'空载',
    legend_wait:'等待',
    legend_pd:'取：绿色 / 放：橙色',
    parking_aria:'停车区状态',
    selection_title:'点选详情',
    clear_selection:'清除选择',
    selection_empty:'点击小车、任务、存取点或货架查看详情。',
    fleet_title:'车辆与路径',
    th_vehicle:'车辆',
    th_location:'位置',
    th_phase:'执行阶段',
    th_cargo:'载货状态',
    th_plan:'剩余计划',
    th_wait:'等待',
    th_distance:'路程',
    th_done:'已完成',
    fleet_controls_aria:'车辆列表显示选项',
    list_collapse:'收回',
    list_more:'显示更多',
    list_all:'显示全部',
    tasks_title:'公共任务列表',
    task_filter_aria:'筛选任务状态',
    filter_all:'全部任务',
    filter_pending:'待分配',
    filter_assigned:'执行中',
    filter_scheduled:'未来发布',
    filter_completed:'已完成',
    th_task:'任务',
    th_pickup:'取货点',
    th_dropoff:'放货点',
    th_state:'状态',
    th_car:'小车',
    th_progress:'货物进度',
    th_release:'发布',
    th_assigned:'接单',
    th_completed:'完成',
    task_controls_aria:'任务列表显示选项',
    roads_title:'单向道路统计',
    th_road:'道路',
    th_dir:'方向',
    th_cap:'容量',
    th_occ:'平均占用率',
    th_blocked_ticks:'堵塞 tick',
    th_blocked_ratio:'堵塞比例',
    activity_title:'运行观察',
    waiting_start:'等待开始。',
    lang_aria:'切换语言为英文',
    waiting_catalog:'等待算法目录。',
    no_params:'此算法暂无可配置参数。',
    default_prefix:'默认',
    active_prefix:'当前生效',
    not_applied:'尚未应用',
    param_report_title:'参数处理记录',
    param_applied_ok:'参数已按下方当前生效值应用。',
    param_ignored:'已忽略未知参数',
    param_defaults:eff=>`已恢复全部默认参数 ${eff}`,
    param_default:eff=>`已使用默认值 ${eff}`,
    timeout_error:sec=>`请求超时（${sec} 秒）。操作可能仍在服务端执行，可重新连接当前世界查看进度。`,
    stalled:(ticks,detail)=>`连续 ${ticks} tick 无移动，${detail}`,
    stalled_blocked:'可点选车辆查看受阻原因',
    stalled_planned:'当前车辆按计划等待',
    stalled_generic:'可点选车辆查看当前状态',
    connection_badge:(backend,id)=>`${backend} · 独立场景 ${id}`,
    fallback_warning:'，已回退 CPU',
    msg_finished:w=>`全部任务完成，小车全部回库${w}`,
    msg_running:w=>`运行中 · 小车按移动计划执行${w}`,
    msg_paused:w=>`已暂停 · 小车按移动计划执行${w}`,
    map_summary:(w,h,s,a,scaled)=>`${w} × ${h} 格 · ${s} 组货架 · ${a} 个存取点${scaled?' · 大场景缩放显示':''}`,
    parking_zone:id=>`${id} 停车区`,
    parking_card_title:id=>`${id} ${id.startsWith('N')?'上':'下'}${id.endsWith('W')?'左':'右'}停车区`,
    parking_card_counts:(p,q)=>`库内合计 ${p} · 其中待出 ${q}`,
    parking_card_io:(entry,exit)=>`入 ${entry} / 出 ${exit}`,
    visible_count:(shown,total)=>`已显示 ${shown} / ${total}`,
    fleet_summary:(total,loaded,queued,shown,paged)=>`${total} 辆 · 载货 ${loaded} · 待出 ${queued}${paged?` · 已显示 ${shown} / ${total}`:''}`,
    steps_count:n=>`${n} 步`,
    task_summary:(m,shown,total,paged)=>`待分配 ${m.pending_tasks} · 执行中 ${m.assigned_tasks} · 未来 ${m.scheduled_tasks} · 已完成 ${m.completed_tasks}${paged?` · 已显示 ${shown} / ${total}`:''}`,
    no_matching_tasks:'当前筛选下没有任务',
    cell_label:id=>`格点 ${id}`,
    none:'无',
    unassigned:'未分配',
    north_side:'北侧',
    south_side:'南侧',
    junction_or_non_road:'路口 / 非道路',
    list_sep:'、',
    vehicle_title:id=>`小车 V${id}`,
    task_title:id=>`任务 T${id}`,
    access_title:id=>`存取点 ${id}`,
    shelf_title:id=>`货架 ${id}`,
    cell_title:id=>`格点 ${id}`,
    road_label:id=>`道路 ${id}`,
    road_title:id=>`单向道路 ${id}`,
    vehicle_loc:loc=>`位置：${loc}`,
    vehicle_goal:g=>`当前目标：${g}`,
    vehicle_task:t=>`当前任务：${t}`,
    vehicle_service:s=>`服务剩余：${s} tick`,
    vehicle_wait:(w,tw)=>`连续 / 累计等待：${w} / ${tw} tick`,
    vehicle_reason:r=>`原因：${r}`,
    vehicle_pickup_dropoff:(p,d)=>`取货 ${p} → 放货 ${d}`,
    vehicle_plan:n=>`剩余移动计划 ${n} 步：`,
    vehicle_plan_parked:'出库后由算法生成移动计划',
    vehicle_plan_empty:'当前没有剩余移动步骤',
    task_pickup:p=>`取货：${p}`,
    task_dropoff:d=>`放货：${d}`,
    task_vehicle:v=>`执行车辆：${v}`,
    task_rel_ass:(r,a)=>`发布 / 接单：${r} / ${a}`,
    task_pd_tick:(p,d)=>`到达取 / 放：${p} / ${d}`,
    task_done_wait:(c,w)=>`完成：${c} · 等待 ${w} tick`,
    task_hint:'地图绿色「取」和橙色「放」标出任务端点。执行中车辆的实际剩余计划以虚线显示。',
    access_detail:(c,id,shelf,side,owner,tasks)=>`坐标 ${c} · 格点 ${id} · 所属货架 ${shelf} · ${side}<br>占用车辆：${owner}<br>关联任务：${tasks}<p class="hint">橙色点表示存取位置，不表示货架库存。</p>`,
    shelf_detail:(x,y,w,h)=>`左上角 [${x}, ${y}] · ${w} × ${h} 格<br>上下两侧各 ${w} 个存取点。货架不可通行。<br>点击货架边的橙色点查看具体存取编号。`,
    cell_detail:(c,kind,road,owner,neighbors)=>`坐标 ${c} · 类型 ${kind} · 道路 ${road}<br>占用车辆：${owner}<br>可通行下一格：${neighbors}`,
    road_detail:(dir,cap,occ,cells,bt,br)=>`方向 ${dir} · 容量 ${cap} 辆 · 平均占用率 ${occ}%<br>格点：${cells}<br>堵塞 ${bt} tick / ${br}%`,
    parking_detail:(p,q,entry,exit,cars)=>`库内 ${p} 辆，其中待出 ${q} 辆<br>入库 ${entry} · 出库 ${exit}<br>停放车辆：${cars}`,
    canvas_pickup:'取',
    canvas_dropoff:'放',
    canvas_entry:'入',
    canvas_exit:'出',
    activity_reuse:'已连接第一个世界，保留当前仿真进度。',
    activity_reset:'场景已重置。所有小车停在 NW，接单后逐一出库。',
    event_assigned:(v,tid)=>`V${v} 接单 T${tid}`,
    event_completed:(v,tid)=>`V${v} 完成 T${tid}`,
    world_failed:reason=>`当前世界已停止：${reason}。可应用配置重置。`,
    json_syntax_error:'JSON 语法无效',
    json_object_error:'配置必须是 JSON 对象',
    missing_algorithm:'缺少通过自检的算法',
    algo_status:(ok,rej)=>`已通过自检 ${ok} 个，未通过 ${rej} 个。`,
    phases:{parked:'停车区待命',idle:'空闲',to_pickup:'前往取货',pickup:'取货服务',to_dropoff:'载货送往放货点',dropoff:'卸货服务',returning:'返回停车区'},
    cargoLabels:{empty:'空载',loading:'取货中',loaded:'载货',unloading:'卸货中',waiting_pickup:'等待取货',in_transit:'运输中',delivered:'已交付'},
    taskLabels:{scheduled:'未来发布',pending:'待分配',assigned:'执行中',completed:'已完成'},
    reasons:{empty_plan:'暂无移动计划',planned_wait:'计划内等待',node_conflict:'多车争用同一格',edge_swap:'禁止交换位置',occupied_by_stopped_vehicle:'前车或目标格未腾空',dispatch_queue:'停车区出库排队'}
  }
};
let lang='en';
const dict=()=>I18N[lang];
const t=(key,...args)=>{const entry=dict()[key];return typeof entry==='function'?entry(...args):entry;};
const algoLabel=entry=>lang==='en'?I18N.en.algorithms[entry.id]?.label||entry.label:entry.label;
const algoDescription=entry=>lang==='en'?I18N.en.algorithms[entry.id]?.description||entry.description:entry.description;
const paramLabel=(entry,field)=>lang==='en'?I18N.en.parameters[entry.id]?.[field.name]?.label||field.label:field.label;
const paramDescription=(entry,field)=>lang==='en'?I18N.en.parameters[entry.id]?.[field.name]?.description||field.description:field.description;
const configNumbers=['vehicles','tasks','seed','rows','columns','shelf_length','shelf_depth','service_ticks','release_interval','dispatch_interval'];
let uiSettings=null,LIST_PAGE_SIZE=0,MAX_CANVAS_SPAN=0;
const listLimits={fleet:LIST_PAGE_SIZE,task:LIST_PAGE_SIZE};
let identity=null,state=null,map=null,running=false,busy=false,timer=null,selection=null,catalog=null,currentConfig=null,lastParameterReport=null;
let pendingStep=null,resetting=false,playGeneration=0,startupFailed=false,worldFailedReason=null,actionError=null,configError=null;
const algorithmDrafts={assignment:new Map(),planning:new Map()};
const paintSurface=document.createElement('canvas');
let cellIndex=new Map(),accessIndex=new Map(),accessByCell=new Map(),layout=null,activity=[];
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const color=v=>colors[v.id%colors.length];
const coord=id=>{const c=cellIndex.get(id);return c?`[${c.x}, ${c.y}]`:'—';};
const accessLabel=id=>accessByCell.get(id)?.id||t('cell_label',id);
const cellSize=()=>Math.max(uiSettings.min_cell_size,Math.min(uiSettings.max_cell_size,Math.floor(MAX_CANVAS_SPAN/Math.max(1,map.width,map.height))));
const badge=v=>`<span class="cargo-badge ${esc(v.cargo_state)}" data-loaded="${v.is_loaded}">${esc(dict().cargoLabels[v.cargo_state]||v.cargo_state)}</span>`;
// Patch in place: keep rows, focus and scroll containers alive across ticks.
function nodeKey(node){return node.nodeType===1&&node.hasAttribute('data-kind')?`${node.tagName}:${node.dataset.kind}:${node.dataset.id}`:null;}
function patchChildren(parent,desired){
  const wanted=Array.from(desired.childNodes),keyed=new Map(Array.from(parent.childNodes).map(n=>[nodeKey(n),n]).filter(([key])=>key!==null));
  for(let i=0;i<wanted.length;i++){
    const next=wanted[i],key=nodeKey(next);let current=key!==null?keyed.get(key):parent.childNodes[i];
    if(!current||current.nodeType!==next.nodeType||(current.nodeType===1&&current.tagName!==next.tagName)||nodeKey(current)!==key){current=next.cloneNode(true);parent.insertBefore(current,parent.childNodes[i]||null);continue;}
    if(current!==parent.childNodes[i])parent.insertBefore(current,parent.childNodes[i]||null);
    if(current.nodeType===3){if(current.data!==next.data)current.data=next.data;continue;}
    if(current.nodeType!==1)continue;
    for(const name of current.getAttributeNames())if(!next.hasAttribute(name))current.removeAttribute(name);
    for(const name of next.getAttributeNames())if(current.getAttribute(name)!==next.getAttribute(name))current.setAttribute(name,next.getAttribute(name));
    patchChildren(current,next);
  }
  while(parent.childNodes.length>wanted.length)parent.lastChild.remove();
}
function patchHTML(element,html){const template=document.createElement('template');template.innerHTML=html;patchChildren(element,template.content);}
function updateText(element,value){const next=String(value);if(element.textContent!==next)element.textContent=next;}
function updateAlgorithmSelectLabels(){
  if(!catalog)return;
  for(const category of ['assignment','planning']){
    const select=$(category);
    for(const option of select.options){
      const entry=catalog.categories[category].find(item=>item.id===option.value);
      if(entry){option.textContent=algoLabel(entry);option.title=algoDescription(entry);}
    }
  }
  updateText($('algorithm-status'),t('algo_status',Object.values(catalog.categories).flat().length,catalog.rejected.length));
}
function applyLanguage(){
  document.documentElement.lang=lang==='zh'?'zh-CN':'en';
  document.title=t('page_title');
  for(const element of document.querySelectorAll('[data-i18n]'))updateText(element,t(element.dataset.i18n));
  for(const element of document.querySelectorAll('[data-i18n-aria]'))element.setAttribute('aria-label',t(element.dataset.i18nAria));
  const toggle=$('lang-toggle');
  if(toggle){
    toggle.setAttribute('aria-label',t('lang_aria'));
    for(const opt of toggle.querySelectorAll('[data-lang-opt]'))opt.classList.toggle('active',opt.dataset.langOpt===lang);
  }
  updateText($('play'),running?t('play_pause'):t('play_start'));
  if(!state){
    updateText($('connection'),startupFailed?t('startup_failed'):t('checking_algorithms'));
    if(actionError)message(formatError(actionError),true);
    else if(!startupFailed)updateText($('message'),t('discovering_algorithms'));
    updateText($('vehicle-title'),t('selection_title'));
    updateText($('vehicle-info'),t('selection_empty'));
    updateText($('activity-log'),t('waiting_start'));
  }
  renderConfigError();
  updateAlgorithmSelectLabels();
  if(catalog)describe();
  if(lastParameterReport!==null)showParameterReport(lastParameterReport);
  if(state&&map)render();
}
function setLanguage(next){
  if(next!=='en'&&next!=='zh')return;
  lang=next;
  applyLanguage();
}
function chosenVehicle(){if(!selection)return null;if(selection.kind==='vehicle')return state.vehicles.find(v=>v.id===selection.id);if(selection.kind==='task'){const t=state.tasks.find(t=>t.id===selection.id);return t?.state==='assigned'?state.vehicles.find(v=>v.id===t.vehicle_id&&v.task_id===t.id):null;}return null;}
function chosenTask(){if(selection?.kind==='task')return state.tasks.find(t=>t.id===selection.id);const v=chosenVehicle();return v?.task_id!==null&&v?.task_id!==undefined?state.tasks.find(t=>t.id===v.task_id):null;}
function select(kind,id){selection={kind,id};render();}
async function api(url,method='GET',body){
  const controller=new AbortController();
  const timeout=uiSettings?.request_timeout_ms??Number(document.querySelector('meta[name="request-timeout-ms"]').content);
  const deadline=setTimeout(()=>controller.abort(),timeout);
  const options={method,signal:controller.signal};
  try{
    if(body!==undefined){options.headers={'Content-Type':'application/json'};options.body=JSON.stringify(body);}
    const response=await fetch(url,options),data=await response.json();
    if(!response.ok){const error=Error(data.error||response.statusText);error.status=response.status;throw error;}
    return data;
  }catch(error){
    if(controller.signal.aborted){const err=Error(t('timeout_error',timeout/1000));err.i18nKey='timeout_error';err.i18nArgs=[timeout/1000];throw err;}
    throw error;
  }finally{clearTimeout(deadline);}
}
function stalledMessage(){
  const waiting=state.vehicles.filter(vehicle=>vehicle.status==='waiting');
  const blocked=waiting.some(vehicle=>vehicle.blocked_reason&&vehicle.blocked_reason!=='planned_wait');
  const planned=waiting.some(vehicle=>vehicle.blocked_reason==='planned_wait');
  const detail=blocked?t('stalled_blocked'):planned?t('stalled_planned'):t('stalled_generic');
  return t('stalled',state.metrics.stalled_ticks,detail);
}
function message(text,error=false){updateText($('message'),text);$('message').classList.toggle('error',error);}
function formatError(error){return error.i18nKey?t(error.i18nKey,...(error.args||[])):error.text;}
function renderConfigError(){const box=$('config-error');if(!box)return;if(configError){updateText(box,formatError(configError));box.hidden=false;}else{updateText(box,'');box.hidden=true;}}
function setConfigError(error){configError=error?.i18nKey?{i18nKey:error.i18nKey,args:error.i18nArgs||[]}:{text:error?.message??String(error)};renderConfigError();$('config-error')?.scrollIntoView?.({block:'nearest'});}
function clearConfigError(){configError=null;renderConfigError();}
function setActionError(error,source='general'){actionError=error?.i18nKey?{source,i18nKey:error.i18nKey,args:error.i18nArgs||[]}:{source,text:error?.message??String(error)};message(formatError(actionError),true);}
function clearActionError(source){if(actionError&&(!source||actionError.source===source))actionError=null;}
function pause(){running=false;playGeneration++;clearTimeout(timer);timer=null;updateText($('play'),t('play_start'));}
function controls(){
  const ready=catalog?.categories.assignment.length&&catalog?.categories.planning.length;
  $('create').disabled=resetting||!ready;$('apply-json').disabled=resetting||!ready;
  // Keep pause available while a step request is in flight. busy guards duplicates.
  for(const id of ['play','step'])$(id).disabled=resetting||!identity||Boolean(state?.finished);
}
function algorithmEntry(category){return catalog?.categories[category].find(entry=>entry.id===$(category).value);}
function algorithmOptions(category){
  const entry=algorithmEntry(category);if(!entry)return {};
  if(!algorithmDrafts[category].has(entry.id))algorithmDrafts[category].set(entry.id,Object.fromEntries((entry.parameters||[]).map(field=>[field.name,field.default])));
  return algorithmDrafts[category].get(entry.id);
}
function renderAlgorithmParameters(category){
  const entry=algorithmEntry(category),container=$(category+'-parameters');if(!entry){container.textContent=t('waiting_catalog');return;}
  const fields=entry.parameters||[],options=algorithmOptions(category),active=currentConfig?.[category]===entry.id;
  const heading=`<h3>${esc(category==='assignment'?t('assignment_label'):t('planning_label'))} · ${esc(algoLabel(entry))}</h3>`;
  const html=fields.map(field=>{
    const key=`parameter-${category}-${field.name}`,value=options[field.name];let input;
    const attributes=`id="${esc(key)}" data-category="${category}" data-parameter="${esc(field.name)}"`;
    if(field.choices?.length){input=`<select ${attributes}>${field.choices.map(choice=>`<option value="${esc(choice)}" ${String(choice)===String(value)?'selected':''}>${esc(choice)}</option>`).join('')}</select>`;}
    else if(field.type==='bool'){input=`<input ${attributes} type="checkbox" ${value?'checked':''}>`;}
    else if(field.type==='str'){input=`<input ${attributes} type="text" value="${esc(value)}">`;}
    else{input=`<input ${attributes} type="number" value="${esc(value)}" step="${field.type==='int'?'1':'any'}" ${field.minimum!==null&&field.minimum!==undefined?`min="${field.minimum}"`:''} ${field.maximum!==null&&field.maximum!==undefined?`max="${field.maximum}"`:''}>`;}
    const applied=active?currentConfig[category+'_options']?.[field.name]:undefined;
    return `<label class="parameter-field" for="${esc(key)}"><span>${esc(paramLabel(entry,field))}</span>${input}<small>${esc(paramDescription(entry,field))}</small><small class="parameter-applied">${esc(t('default_prefix'))} ${esc(field.default)} · ${applied!==undefined?`${esc(t('active_prefix'))} ${esc(applied)}`:esc(t('not_applied'))}</small></label>`;
  }).join('');
  container.innerHTML=heading+(fields.length?html:`<p class="hint no-parameters">${esc(t('no_params'))}</p>`);
}
function describe(){
  for(const category of ['assignment','planning']){
    const entry=algorithmEntry(category);
    $(category+'-description').textContent=entry?algoDescription(entry):'';
    renderAlgorithmParameters(category);
  }
}
function parameterInputValue(field,input){
  if(field.type==='bool')return input.type==='checkbox'?input.checked:input.value==='true';
  if(field.choices?.length){
    const raw=input.value,match=field.choices.find(choice=>String(choice)===raw);
    return match!==undefined?match:raw;
  }
  if(field.type==='int'||field.type==='float')return input.value===''?null:Number(input.value);
  return input.value;
}
$('algorithm-parameters').addEventListener('input',event=>{
  const input=event.target;if(!input.dataset.parameter)return;
  const category=input.dataset.category,field=algorithmEntry(category).parameters.find(p=>p.name===input.dataset.parameter);
  algorithmOptions(category)[field.name]=parameterInputValue(field,input);
  $('config-json').value=JSON.stringify(configuration(),null,2);
});
$('reset-parameters').onclick=()=>{
  for(const category of ['assignment','planning'])algorithmDrafts[category].delete($(category).value);
  describe();$('config-json').value=JSON.stringify(configuration(),null,2);
};

function showParameterReport(report){
  lastParameterReport=report;
  const rows=[];
  for(const category of ['assignment','planning'])for(const change of report?.[category]?.adjustments||[]){
    const result=change.action==='ignored'?t('param_ignored'):change.action==='defaults'?t('param_defaults',JSON.stringify(change.effective)):t('param_default',JSON.stringify(change.effective));
    const catLabel=category==='assignment'?t('assignment_label'):t('planning_label');
    rows.push(`<li>${esc(catLabel)} · ${esc(change.parameter)}: ${esc(change.requested)} — ${esc(result)}</li>`);
  }
  $('parameter-adjustments').innerHTML=rows.length?`<strong>${esc(t('param_report_title'))}</strong><ul>${rows.join('')}</ul>`:esc(t('param_applied_ok'));
}
function activityText(entry){
  if(entry.i18nKey)return t(entry.i18nKey);
  const text=String(entry.text??'');
  const assigned=text.match(/^V(\d+) assigned T(\d+)$/);
  if(assigned)return t('event_assigned',assigned[1],assigned[2]);
  const completed=text.match(/^V(\d+) completed T(\d+)$/);
  if(completed)return t('event_completed',completed[1],completed[2]);
  return text;
}
function render(){
  if(!state||!map)return;
  $('tick').textContent=state.tick;$('completed').textContent=`${state.metrics.completed_tasks} / ${state.metrics.total_tasks}`;
  $('wait').textContent=state.metrics.wait;$('on-road').textContent=`${state.metrics.loaded} / ${state.vehicles.filter(v=>v.cell_id!==null).length}`;
  const scale=cellSize();
  $('map-summary').textContent=t('map_summary',map.width,map.height,map.shelves.length,map.access_points.length,scale<uiSettings.max_cell_size);
  $('connection').textContent=t('connection_badge',state.backend.effective.toUpperCase(),identity.slice(0,6));
  const warning=state.backend.fallback_reason?t('fallback_warning'):'';
  if(state.finished)pause();
  if(actionError)message(formatError(actionError),true);else if(worldFailedReason)message(t('world_failed',worldFailedReason),true);else if(state.finished)message(t('msg_finished',warning));else if(state.metrics.stalled_ticks>=uiSettings.stall_warning_ticks)message(`${stalledMessage()}${warning}`);else message(running?t('msg_running',warning):t('msg_paused',warning));
  renderConfigError();
  draw();renderParking();renderFleet();renderTasks();renderRoads();renderSelection();
  patchHTML($('activity-log'),activity.slice(-uiSettings.activity_display_limit).map(e=>`<div class="event-row"><span>T${e.tick}</span>${esc(activityText(e))}</div>`).join('')||esc(t('waiting_start')));
}
function renderParking(){
  patchHTML($('parking-cards'),state.parking.map(p=>`<button class="parking-card" data-kind="parking" data-id="${p.id}"><strong>${esc(t('parking_card_title',p.id))}</strong>${esc(t('parking_card_counts',p.parked,p.queued))}<br><small>${esc(t('parking_card_io',coord(p.entry),coord(p.exit)))}</small></button>`).join(''));
}
function renderListControls(kind,total,shown){
  $(kind+'-list-controls').hidden=total<=LIST_PAGE_SIZE;
  $(kind+'-collapse').disabled=listLimits[kind]<=LIST_PAGE_SIZE;
  $(kind+'-more').disabled=shown>=total;
  $(kind+'-all').disabled=shown>=total;
  updateText($(kind+'-visible-count'),t('visible_count',shown,total));
}
function changeListLimit(kind,action){
  if(!state)return;
  const total=kind==='fleet'?state.vehicles.length:state.tasks.filter(task=>$('task-filter').value==='all'||task.state===$('task-filter').value).length;
  if(action==='collapse')listLimits[kind]=LIST_PAGE_SIZE;
  else if(action==='more')listLimits[kind]=Math.min(total,listLimits[kind]+LIST_PAGE_SIZE);
  else if(action==='all')listLimits[kind]=Infinity;
  if(kind==='fleet')renderFleet();else renderTasks();
  if(action==='collapse')$(kind+'-list').closest('.table-wrap').scrollTop=0;
}
for(const kind of ['fleet','task'])$(kind+'-list-controls').addEventListener('click',event=>{
  const button=event.target.closest('button[data-list-action]');if(!button||button.disabled)return;
  changeListLimit(kind,button.dataset.listAction);
});
function renderFleet(){
  const chosen=chosenVehicle(),shown=state.vehicles.slice(0,listLimits.fleet),d=dict();
  $('fleet-summary').textContent=t('fleet_summary',state.vehicles.length,state.metrics.loaded,state.metrics.queued,shown.length,state.vehicles.length>LIST_PAGE_SIZE);
  patchHTML($('fleet-list'),shown.map(v=>`<tr data-kind="vehicle" data-id="${v.id}" tabindex="0" aria-selected="${chosen?.id===v.id}" class="${chosen?.id===v.id?'selected':''}"><td><span class="vehicle-tag"><i style="background:${color(v)}"></i>V${v.id}</span></td><td>${v.cell_id!==null?coord(v.cell_id):esc(t('parking_zone',v.parking))}</td><td>${esc(d.phases[v.execution_state]||v.execution_state)}</td><td>${badge(v)}</td><td>${esc(t('steps_count',v.plan.length))}</td><td>${v.wait}</td><td>${v.distance}</td><td>${v.completed_tasks}</td></tr>`).join(''));
  renderListControls('fleet',state.vehicles.length,shown.length);
}
function pointButton(id){const a=accessByCell.get(id);return `<button class="cell-button" data-kind="${a?'access':'cell'}" data-id="${a?a.id:id}">${esc(accessLabel(id))}<br>${coord(id)}</button>`;}
function renderTasks(){
  const picked=chosenTask(),filter=$('task-filter').value,m=state.metrics,d=dict();
  const matched=state.tasks.filter(t=>filter==='all'||t.state===filter),shown=matched.slice(0,listLimits.task);
  $('task-summary').textContent=t('task_summary',m,shown.length,matched.length,matched.length>LIST_PAGE_SIZE);
  patchHTML($('task-list'),shown.map(task=>`<tr data-kind="task" data-id="${task.id}" tabindex="0" aria-selected="${picked?.id===task.id}" class="${picked?.id===task.id?'selected':''}"><td>T${task.id}</td><td>${pointButton(task.pickup)}</td><td>${pointButton(task.dropoff)}</td><td>${esc(d.taskLabels[task.state]||task.state)}</td><td>${task.vehicle_id!==null?`V${task.vehicle_id}`:'—'}</td><td>${esc(d.cargoLabels[task.cargo_state]||task.cargo_state)}</td><td>${task.release_tick}</td><td>${task.assigned_tick??'—'}</td><td>${task.completed_tick??'—'}</td><td>${task.wait}</td></tr>`).join('')||`<tr><td colspan="10">${esc(t('no_matching_tasks'))}</td></tr>`);
  renderListControls('task',matched.length,shown.length);
}
function renderRoads(){
  patchHTML($('road-list'),state.roads.map(r=>`<tr data-kind="road" data-id="${r.id}" tabindex="0" class="${selection?.kind==='road'&&selection.id===r.id?'selected':''}"><td>${esc(t('road_label',r.id))}</td><td>${r.direction}</td><td>${r.capacity}</td><td>${(r.occupancy*100).toFixed(1)}%</td><td>${r.blocked_ticks}</td><td>${(r.blocked_ratio*100).toFixed(1)}%</td></tr>`).join(''));
}
function renderSelection(){
  const d=dict();
  let title=t('selection_title'),html=esc(t('selection_empty'));const v=chosenVehicle(),task=chosenTask();
  if(selection?.kind==='vehicle'&&v){
    title=t('vehicle_title',v.id);
    const loc=v.cell_id!==null?`${coord(v.cell_id)} · ${t('cell_label',v.cell_id)}`:t('parking_zone',v.parking);
    const goal=v.goal_id!==null?`${accessLabel(v.goal_id)} ${coord(v.goal_id)}`:t('none');
    const planBody=v.plan.length?esc(v.plan.map(id=>coord(id)).join(' → ')):esc(v.cell_id===null?t('vehicle_plan_parked'):t('vehicle_plan_empty'));
    html=`<div class="detail-title">${badge(v)} · ${esc(d.phases[v.execution_state]||v.execution_state)}</div><div class="detail-grid"><span>${esc(t('vehicle_loc',loc))}</span><span>${esc(t('vehicle_goal',goal))}</span><span>${esc(t('vehicle_task',v.task_id!==null?`T${v.task_id}`:t('none')))}</span><span>${esc(t('vehicle_service',v.service_remaining))}</span><span>${esc(t('vehicle_wait',v.wait,v.total_wait))}</span><span>${esc(t('vehicle_reason',d.reasons[v.blocked_reason]||v.blocked_reason||t('none')))}</span></div>${task?`<div>${esc(t('vehicle_pickup_dropoff',`${accessLabel(task.pickup)} ${coord(task.pickup)}`,`${accessLabel(task.dropoff)} ${coord(task.dropoff)}`))}</div>`:''}<div class="detail-plan">${esc(t('vehicle_plan',v.plan.length))}${planBody}</div>`;
  }
  else if(selection?.kind==='task'&&task){
    title=t('task_title',task.id);
    html=`<div class="detail-title">${esc(d.taskLabels[task.state]||task.state)} · ${esc(d.cargoLabels[task.cargo_state]||task.cargo_state)}</div><div class="detail-grid"><span>${esc(t('task_pickup',`${accessLabel(task.pickup)} ${coord(task.pickup)}`))}</span><span>${esc(t('task_dropoff',`${accessLabel(task.dropoff)} ${coord(task.dropoff)}`))}</span><span>${esc(t('task_vehicle',task.vehicle_id!==null?`V${task.vehicle_id}`:t('unassigned')))}</span><span>${esc(t('task_rel_ass',task.release_tick,task.assigned_tick??'—'))}</span><span>${esc(t('task_pd_tick',task.pickup_tick??'—',task.dropoff_tick??'—'))}</span><span>${esc(t('task_done_wait',task.completed_tick??'—',task.wait))}</span></div><p class="hint">${esc(t('task_hint'))}</p>`;
  }
  else if(selection?.kind==='access'){
    const a=accessIndex.get(selection.id);
    if(a){
      title=t('access_title',a.id);
      const tasks=state.tasks.filter(item=>item.pickup===a.cell_id||item.dropoff===a.cell_id);
      const owner=state.occupancy[String(a.cell_id)]!==undefined?`V${state.occupancy[String(a.cell_id)]}`:t('none');
      const taskList=tasks.map(item=>`T${item.id} (${d.taskLabels[item.state]||item.state})`).join(t('list_sep'))||t('none');
      html=t('access_detail',coord(a.cell_id),a.cell_id,esc(a.shelf_id),a.side==='N'?t('north_side'):t('south_side'),esc(owner),esc(taskList));
    }
  }
  else if(selection?.kind==='shelf'){
    const shelf=map.shelves.find(s=>s.id===selection.id);
    if(shelf){title=t('shelf_title',shelf.id);html=t('shelf_detail',shelf.x,shelf.y,shelf.width,shelf.height);}
  }
  else if(selection?.kind==='cell'){
    const c=cellIndex.get(selection.id);
    if(c){
      title=t('cell_title',c.id);
      const owner=state.occupancy[String(c.id)];
      html=t('cell_detail',coord(c.id),esc(c.kind),c.road_id??t('junction_or_non_road'),owner!==undefined?`V${owner}`:t('none'),c.neighbors.map(coord).join(t('list_sep'))||t('none'));
    }
  }
  else if(selection?.kind==='road'){
    const r=map.roads.find(r=>r.id===selection.id),m=state.roads.find(r=>r.id===selection.id);
    if(r){title=t('road_title',r.id);html=t('road_detail',r.direction,r.cells.length,(m.occupancy*100).toFixed(1),r.cells.map(coord).join(' → '),m.blocked_ticks,(m.blocked_ratio*100).toFixed(1));}
  }
  else if(selection?.kind==='parking'){
    const p=state.parking.find(p=>p.id===selection.id);
    if(p){
      title=t('parking_zone',p.id);
      const cars=state.vehicles.filter(v=>v.cell_id===null&&v.parking===p.id).map(v=>`V${v.id}`).join(t('list_sep'))||t('none');
      html=t('parking_detail',p.parked,p.queued,coord(p.entry),coord(p.exit),esc(cars));
    }
  }
  updateText($('vehicle-title'),title);patchHTML($('vehicle-info'),html);
}
function rounded(ctx,x,y,w,h,r){ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();}
function cellFrame(ctx,id,label,tint){const c=cellIndex.get(id);if(!c)return;const s=layout.s;ctx.strokeStyle=tint;ctx.fillStyle=tint+'18';ctx.lineWidth=2;rounded(ctx,(c.x+.07)*s,(c.y+.07)*s,s*.86,s*.86,3);ctx.fill();ctx.stroke();if(label){ctx.fillStyle=tint;ctx.font=`bold ${s*.36}px sans-serif`;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(label,(c.x+.5)*s,(c.y+.5)*s,s*.78);}}
function route(ctx,v,emphasized){if(v.cell_id===null||!v.plan.length)return;const s=layout.s,cells=[v.cell_id,...v.plan].map(id=>cellIndex.get(id));ctx.save();ctx.strokeStyle=color(v);ctx.globalAlpha=emphasized?.85:.25;ctx.lineWidth=emphasized?2.4:1.2;ctx.setLineDash([s*.2,s*.14]);ctx.beginPath();cells.forEach((c,i)=>i?ctx.lineTo((c.x+.5)*s,(c.y+.5)*s):ctx.moveTo((c.x+.5)*s,(c.y+.5)*s));ctx.stroke();ctx.setLineDash([]);for(let i=1;i<cells.length;i+=3){const a=cells[i-1],b=cells[i],dx=b.x-a.x,dy=b.y-a.y;if(!dx&&!dy)continue;const x=(b.x+.5)*s,y=(b.y+.5)*s;ctx.beginPath();ctx.moveTo(x-dx*5-dy*3,y-dy*5+dx*3);ctx.lineTo(x,y);ctx.lineTo(x-dx*5+dy*3,y-dy*5-dx*3);ctx.stroke();}ctx.restore();}
function draw(){
  const canvas=$('map'),ctx=paintSurface.getContext('2d'),s=cellSize(),ox=16,oy=58,w=map.width*s+ox*2,h=map.height*s+oy*2,ratio=window.devicePixelRatio||1;
  const pixelWidth=Math.round(w*ratio),pixelHeight=Math.round(h*ratio);
  for(const surface of [canvas,paintSurface]){if(surface.width!==pixelWidth)surface.width=pixelWidth;if(surface.height!==pixelHeight)surface.height=pixelHeight;}
  layout={s,ox,oy,w,h};ctx.setTransform(ratio,0,0,ratio,0,0);ctx.clearRect(0,0,w,h);ctx.save();ctx.translate(ox,oy);
  for(const c of map.cells){ctx.fillStyle=c.kind==='junction'?'#e2eff0':'#f0f4f5';ctx.fillRect(c.x*s,c.y*s,s,s);}
  ctx.strokeStyle='#dce5e8';ctx.lineWidth=.6;ctx.beginPath();for(let x=0;x<=map.width;x++){ctx.moveTo(x*s,0);ctx.lineTo(x*s,map.height*s);}for(let y=0;y<=map.height;y++){ctx.moveTo(0,y*s);ctx.lineTo(map.width*s,y*s);}ctx.stroke();
  if($('show-lanes').checked)for(const c of map.cells){if(c.kind!=='road'||!c.neighbors.length||(c.x+c.y)%2)continue;const n=cellIndex.get(c.neighbors[0]),dx=n.x-c.x,dy=n.y-c.y,x=(c.x+.5)*s,y=(c.y+.5)*s;ctx.strokeStyle='#adbec7';ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(x-dx*4,y-dy*4);ctx.lineTo(x+dx*4,y+dy*4);ctx.moveTo(x+dx*4-dx*3-dy*3,y+dy*4-dy*3+dx*3);ctx.lineTo(x+dx*4,y+dy*4);ctx.lineTo(x+dx*4-dx*3+dy*3,y+dy*4-dy*3-dx*3);ctx.stroke();}
  for(const shelf of map.shelves){const x=shelf.x*s+2,y=shelf.y*s+2,sw=shelf.width*s-4,sh=shelf.height*s-4,chosen=selection?.kind==='shelf'&&selection.id===shelf.id;ctx.fillStyle=chosen?'#96b4bf':'#a8bbc6';ctx.strokeStyle=chosen?'#267487':'#8da4b3';ctx.lineWidth=chosen?2.5:1;rounded(ctx,x,y,sw,sh,3);ctx.fill();ctx.stroke();ctx.lineWidth=.7;ctx.beginPath();for(let i=1;i<shelf.width;i++){ctx.moveTo((shelf.x+i)*s,y);ctx.lineTo((shelf.x+i)*s,y+sh);}for(let i=1;i<shelf.height;i++){ctx.moveTo(x,(shelf.y+i)*s);ctx.lineTo(x+sw,(shelf.y+i)*s);}ctx.stroke();ctx.fillStyle=chosen?'#96b4bf':'#a8bbc6';const labelWidth=Math.min(62,sw*.7);ctx.fillRect(x+(sw-labelWidth)/2,y+sh/2-8,labelWidth,16);ctx.fillStyle='white';ctx.font='bold 11px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(shelf.id,x+sw/2,y+sh/2);}
  if($('show-access').checked)for(const a of map.access_points){const picked=selection?.kind==='access'&&selection.id===a.id;ctx.fillStyle=picked?'#ad651d':'#d7a16a';ctx.beginPath();ctx.arc((a.x+.5)*s,(a.y+(a.side==='N'?.84:.16))*s,picked?4:2.3,0,Math.PI*2);ctx.fill();}
  const v=chosenVehicle(),task=chosenTask();if($('show-routes').checked){if($('all-routes').checked)for(const other of state.vehicles)if(other.id!==v?.id)route(ctx,other,false);if(v)route(ctx,v,true);}
  if(selection?.kind==='road'){const r=map.roads.find(r=>r.id===selection.id);if(r)for(const c of r.cells)cellFrame(ctx,c.id,'','#338a9c');}
  if(v?.goal_id!==null&&v?.goal_id!==undefined)cellFrame(ctx,v.goal_id,'',color(v));
  if(task){cellFrame(ctx,task.pickup,t('canvas_pickup'),'#38896d');cellFrame(ctx,task.dropoff,t('canvas_dropoff'),'#b97839');}
  for(const p of state.parking){const west=p.id.endsWith('W'),north=p.id.startsWith('N'),bw=154,bx=west?0:map.width*s-bw,by=north?-49:map.height*s+12;ctx.fillStyle=selection?.kind==='parking'&&selection.id===p.id?'#dfefe7':'#f3f9f7';ctx.strokeStyle='#b8d1c7';ctx.lineWidth=1;rounded(ctx,bx,by,bw,36,5);ctx.fill();ctx.stroke();ctx.fillStyle='#34745b';ctx.font='bold 10px sans-serif';ctx.textAlign='left';ctx.textBaseline='middle';ctx.fillText(t('parking_zone',p.id),bx+8,by+11);ctx.font='10px sans-serif';ctx.fillStyle='#748c80';ctx.fillText(t('parking_card_counts',p.parked,p.queued),bx+8,by+25);cellFrame(ctx,p.entry,t('canvas_entry'),'#5f9b82');cellFrame(ctx,p.exit,t('canvas_exit'),'#598aa4');}
  for(const car of state.vehicles){if(car.cell_id===null)continue;const c=cellIndex.get(car.cell_id),x=(c.x+.5)*s,y=(c.y+.5)*s;if(v?.id===car.id){ctx.fillStyle='white';ctx.strokeStyle=color(car);ctx.lineWidth=2;ctx.beginPath();ctx.arc(x,y,s*.46,0,Math.PI*2);ctx.fill();ctx.stroke();}ctx.fillStyle=color(car);ctx.beginPath();ctx.arc(x,y,s*.32,0,Math.PI*2);ctx.fill();ctx.fillStyle='white';ctx.font='bold 10px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(car.id,x,y);ctx.fillStyle=car.is_loaded?'#edb148':'white';ctx.strokeStyle=car.is_loaded?'#ad7620':'#94a89b';ctx.lineWidth=1;rounded(ctx,x+s*.16,y+s*.13,s*.24,s*.22,1);ctx.fill();ctx.stroke();if(car.status==='waiting'||car.status==='queued'){ctx.fillStyle='#e6ad47';ctx.strokeStyle='white';ctx.beginPath();ctx.arc(x-s*.25,y-s*.25,3.4,0,Math.PI*2);ctx.fill();ctx.stroke();}if(car.status==='servicing'){ctx.strokeStyle='#7794ce';ctx.lineWidth=2.5;ctx.beginPath();ctx.arc(x,y,s*.38,-Math.PI*.8,Math.PI*.6);ctx.stroke();}}
  if(selection?.kind==='access'){const a=accessIndex.get(selection.id);if(a)cellFrame(ctx,a.cell_id,'','#bd873b');}else if(selection?.kind==='cell')cellFrame(ctx,selection.id,'','#bd873b');
  ctx.restore();
  // Publish a completed frame in one draw; never clear the visible canvas.
  const visible=canvas.getContext('2d');visible.setTransform(1,0,0,1,0,0);visible.globalCompositeOperation='copy';visible.drawImage(paintSurface,0,0);visible.globalCompositeOperation='source-over';
}
function configureUI(settings){
  uiSettings=settings.frontend;
  LIST_PAGE_SIZE=uiSettings.list_page_size;
  MAX_CANVAS_SPAN=uiSettings.max_canvas_span;
  listLimits.fleet=LIST_PAGE_SIZE;listLimits.task=LIST_PAGE_SIZE;
  for(const name of configNumbers){
    const input=$(name),bounds=settings.numeric_bounds[name];
    input.min=bounds[0];input.max=bounds[1];input.value=settings.scenario[name];
  }
  $('device').value=settings.scenario.device;
  for(const id of ['speed','speed-value']){
    $(id).min=uiSettings.request_rate_min;$(id).max=uiSettings.request_rate_max;
    $(id).value=uiSettings.request_rate_default;
  }
  $('batch').min=uiSettings.step_batch_min;$('batch').max=uiSettings.step_batch_max;
  $('batch').value=uiSettings.step_batch_default;
}
function configuration(){const config={assignment:$('assignment').value,planning:$('planning').value,device:$('device').value,assignment_options:{...algorithmOptions('assignment')},planning_options:{...algorithmOptions('planning')}};for(const name of configNumbers)config[name]=Number($(name).value);return config;}
function fillConfiguration(config){currentConfig=config;for(const category of ['assignment','planning'])if(config[category])algorithmDrafts[category].set(config[category],{...config[category+'_options']});for(const name of configNumbers)if(config[name]!==undefined)$(name).value=config[name];for(const name of ['assignment','planning','device'])if(config[name]!==undefined)$(name).value=config[name];$('config-json').value=JSON.stringify(config,null,2);describe();}
async function create(config,reuse=false){
  if(resetting)return;const requested=config||configuration();resetting=true;pause();controls();
  if(pendingStep)await pendingStep;
  busy=true;
  try{const result=reuse?await api('/api/worlds/first'):await api('/api/worlds','POST',{config:requested});
    listLimits.fleet=LIST_PAGE_SIZE;listLimits.task=LIST_PAGE_SIZE;identity=result.world_id;state=result.state;map=state.map;cellIndex=new Map(map.cells.map(c=>[c.id,c]));accessIndex=new Map(map.access_points.map(a=>[a.id,a]));accessByCell=new Map(map.access_points.map(a=>[a.cell_id,a]));
    selection=state.vehicles.length?{kind:'vehicle',id:state.vehicles[0].id}:null;activity=[{tick:state.tick,i18nKey:reuse?'activity_reuse':'activity_reset',text:t(reuse?'activity_reuse':'activity_reset')}];startupFailed=false;clearConfigError();clearActionError();worldFailedReason=result.failed||null;fillConfiguration(result.config||requested);showParameterReport(result.parameters);render();
  }catch(error){if(!state||reuse){setActionError(error,!state?'startup':'reconnect');if(!state){clearConfigError();startupFailed=true;updateText($('connection'),t('startup_failed'));}}else{setConfigError(error);render();}}finally{busy=false;resetting=false;controls();}
}
async function advance(ticks){
  if(busy||resetting||!identity||state.finished)return;busy=true;controls();
  pendingStep=(async()=>{
    try{const result=await api(`/api/worlds/${identity}/step`,'POST',{ticks});clearActionError('step');clearActionError('reconnect');state=result.state;for(const record of state.event_records||(state.events||[]).map(text=>({tick:state.tick,text})))activity.push(record);activity=activity.slice(-uiSettings.activity_limit);render();}
    catch(error){
      pause();
      if(error.status===404){
        // Defer reconnection until this request and pendingStep have settled.
        if(!resetting)setTimeout(()=>create(undefined,true),0);
      }else setActionError(error,'step');
    }finally{busy=false;controls();}
  })();
  try{await pendingStep;}finally{pendingStep=null;}
}
async function loop(generation){
  if(!running||generation!==playGeneration)return;
  // A resumed run waits for the previous request before starting its own cycle.
  if(pendingStep)await pendingStep;
  if(!running||generation!==playGeneration)return;
  await advance(Number($('batch').value));
  if(running&&generation===playGeneration)timer=setTimeout(()=>loop(generation),1000/Number($('speed').value));
}
function setRequestRate(value){
  const parsed=Number(value);if(!uiSettings||!Number.isFinite(parsed)||value==='')return;
  const rate=Math.max(uiSettings.request_rate_min,Math.min(uiSettings.request_rate_max,Math.round(parsed)));$('speed').value=rate;$('speed-value').value=rate;
}
$('lang-toggle').onclick=()=>setLanguage(lang==='en'?'zh':'en');
$('speed').oninput=()=>setRequestRate($('speed').value);
$('speed-value').oninput=()=>setRequestRate($('speed-value').value);
$('speed-value').onchange=()=>setRequestRate($('speed-value').value||$('speed').value);
$('create').onclick=()=>create();$('step').onclick=()=>{pause();advance(1);};
$('apply-json').onclick=()=>{let config;try{config=JSON.parse($('config-json').value);}catch(_error){const err=Error(t('json_syntax_error'));err.i18nKey='json_syntax_error';setConfigError(err);return;}if(!config||Array.isArray(config)||typeof config!=='object'){const err=Error(t('json_object_error'));err.i18nKey='json_object_error';setConfigError(err);return;}create(config);};
$('play').onclick=()=>{if(running){pause();render();}else if(state&&!state.finished){running=true;$('play').textContent=t('play_pause');loop(++playGeneration);}};
$('clear-selection').onclick=()=>{selection=null;render();};
for(const id of ['show-lanes','show-access','show-routes','all-routes'])$(id).onchange=()=>draw();
$('task-filter').onchange=()=>{listLimits.task=LIST_PAGE_SIZE;renderTasks();$('task-list').closest('.table-wrap').scrollTop=0;};for(const category of ['assignment','planning'])$(category).onchange=()=>{describe();$('config-json').value=JSON.stringify(configuration(),null,2);};
function chooseFromElement(element){const kind=element.dataset.kind,id=element.dataset.id;select(kind,['vehicle','task','cell','road'].includes(kind)?Number(id):id);}
for(const id of ['fleet-list','task-list','road-list','parking-cards']){
  $(id).addEventListener('click',event=>{const target=event.target.closest('[data-kind]');if(target){event.stopPropagation();chooseFromElement(target);}});
  $(id).addEventListener('keydown',event=>{if((event.key==='Enter'||event.key===' ')&&event.target.matches('tr[data-kind]')){event.preventDefault();chooseFromElement(event.target);}});
}
$('map').onclick=event=>{
  if(!map||!state||!layout)return;const box=$('map').getBoundingClientRect(),s=layout.s,x=(event.clientX-box.left)/box.width*layout.w-layout.ox,y=(event.clientY-box.top)/box.height*layout.h-layout.oy;
  for(const p of state.parking){const bx=p.id.endsWith('W')?0:map.width*s-154,by=p.id.startsWith('N')?-49:map.height*s+12;if(x>=bx&&x<=bx+154&&y>=by&&y<=by+36){select('parking',p.id);return;}}
  const cell=map.cells.find(c=>c.x===Math.floor(x/s)&&c.y===Math.floor(y/s));if(!cell)return;
  const vehicle=state.vehicles.find(v=>v.cell_id===cell.id);if(vehicle){select('vehicle',vehicle.id);return;}
  if($('show-access').checked){const point=map.access_points.find(a=>Math.hypot(x-(a.x+.5)*s,y-(a.y+(a.side==='N'?.84:.16))*s)<=s*.28);if(point){select('access',point.id);return;}}
  if(cell.kind==='shelf'){const shelf=map.shelves.find(sh=>cell.x>=sh.x&&cell.x<sh.x+sh.width&&cell.y>=sh.y&&cell.y<sh.y+sh.height);if(shelf){select('shelf',shelf.id);return;}}
  select('cell',cell.id);
};
applyLanguage();
(async()=>{try{const settings=await api('/api/settings');configureUI(settings);catalog=await api('/api/algorithms');for(const category of ['assignment','planning']){const select=$(category);for(const entry of catalog.categories[category]){const option=document.createElement('option');option.value=entry.id;option.textContent=algoLabel(entry);option.title=algoDescription(entry);select.append(option);}select.disabled=select.options.length===0;const preferred=settings.scenario[category];select.value=Array.from(select.options).some(option=>option.value===preferred)?preferred:(select.options[0]?.value||'');}if(!$('assignment').options.length||!$('planning').options.length){const err=Error(t('missing_algorithm'));err.i18nKey='missing_algorithm';throw err;}updateAlgorithmSelectLabels();$('create').disabled=false;await create(undefined,true);}catch(error){startupFailed=true;setActionError(error,'startup');$('connection').textContent=t('startup_failed');}})();