// Enhanced Medical Mapping Visualization
class MappingVisualizer {
    constructor() {
        this.errorHandler = window.errorHandler;
        this.plotlyElement = document.getElementById('mapping3D');
        this.lastData = null;
    }

    async initialize() {
        try {
            await this.loadAndRenderData();
            this.setupEventListeners();
            this.startAutoRefresh();
        } catch (error) {
            this.handleVisualizationError(error);
        }
    }

    async loadAndRenderData() {
        try {
            const response = await window.medicalAPI.request('/mapping/api/visualization-data');
            if (response.success && response.data) {
                this.lastData = response.data;
                this.renderVisualization(response.data);
            } else {
                throw new Error('Failed to load visualization data');
            }
        } catch (error) {
            throw new Error(`Data loading error: ${error.message}`);
        }
    }

    renderVisualization(data) {
        if (!this.plotlyElement) {
            console.error('Mapping visualization element not found');
            return;
        }

        // Show loading state
        this.plotlyElement.innerHTML = `
            <div class="text-center text-white">
                <i class="fas fa-spinner fa-spin fa-2x mb-3"></i>
                <h5>Loading Visualization...</h5>
                <p>Preparing interactive 3D mapping data</p>
            </div>
        `;

        // Create traces for the visualization
        const traces = this.createVisualizationTraces(data);
        const layout = this.createVisualizationLayout(data);
        const config = this.createVisualizationConfig();

        // Render the plot
        Plotly.newPlot(this.plotlyElement, traces, layout, config)
            .then(() => {
                // Add click event handling
                this.plotlyElement.on('plotly_click', (eventData) => {
                    if (eventData.points && eventData.points[0]) {
                        const point = eventData.points[0];
                        if (point.data.name === 'TRADMED Terms' || point.data.name === 'ICD-11 Codes') {
                            this.showNodeDetails(point, point.data.name);
                        }
                    }
                });
            })
            .catch(error => {
                this.handleVisualizationError(error);
            });
    }

    createVisualizationTraces(data) {
        const traces = [];
        const tradmedNodes = data.nodes.filter(n => n.type === 'tradmed');
        const icd11Nodes = data.nodes.filter(n => n.type === 'icd11');

        // TRADMED nodes
        if (tradmedNodes.length > 0) {
            traces.push({
                x: tradmedNodes.map(() => 0),
                y: tradmedNodes.map((_, i) => i * 2),
                z: tradmedNodes.map(n => n.mappings_count * 0.5),
                mode: 'markers+text',
                type: 'scatter3d',
                name: 'TRADMED Terms',
                marker: {
                    size: tradmedNodes.map(n => Math.max(8, n.mappings_count * 3)),
                    color: '#28a745',
                    symbol: 'circle',
                    line: { color: '#ffffff', width: 2 }
                },
                text: tradmedNodes.map(n => n.label),
                textposition: 'middle right',
                textfont: { size: 10, color: '#ffffff' },
                hovertemplate:
                    '<b>%{text}</b><br>' +
                    'System: %{customdata.system}<br>' +
                    'Type: %{customdata.term_type}<br>' +
                    'Mappings: %{customdata.mappings_count}<br>' +
                    'Description: %{customdata.description}' +
                    '<extra></extra>',
                customdata: tradmedNodes.map(n => ({
                    system: n.system,
                    term_type: n.term_type,
                    mappings_count: n.mappings_count,
                    description: n.description
                }))
            });
        }

        // ICD-11 nodes
        if (icd11Nodes.length > 0) {
            traces.push({
                x: icd11Nodes.map(() => 10),
                y: icd11Nodes.map((_, i) => i * 2),
                z: icd11Nodes.map(n => n.mappings_count * 0.5),
                mode: 'markers+text',
                type: 'scatter3d',
                name: 'ICD-11 Codes',
                marker: {
                    size: icd11Nodes.map(n => Math.max(8, n.mappings_count * 3)),
                    color: '#007bff',
                    symbol: 'square',
                    line: { color: '#ffffff', width: 2 }
                },
                text: icd11Nodes.map(n => n.label),
                textposition: 'middle left',
                textfont: { size: 10, color: '#ffffff' },
                hovertemplate:
                    '<b>%{customdata.code}</b><br>' +
                    '%{customdata.label}<br>' +
                    'Category: %{customdata.category}<br>' +
                    'Mappings: %{customdata.mappings_count}<br>' +
                    'Description: %{customdata.description}' +
                    '<extra></extra>',
                customdata: icd11Nodes.map(n => ({
                    code: n.code,
                    label: n.label,
                    category: n.category,
                    mappings_count: n.mappings_count,
                    description: n.description
                }))
            });
        }

        // Mapping connections
        if (data.edges && data.edges.length > 0) {
            const connectionLines = {
                x: [], y: [], z: [],
                mode: 'lines',
                type: 'scatter3d',
                name: 'Mappings',
                line: {
                    color: data.edges.map(e => e.is_verified ? '#ffc107' : '#17a2b8'),
                    width: data.edges.map(e => Math.max(2, e.confidence * 8))
                },
                hovertemplate:
                    'Confidence: %{customdata.confidence:.2f}<br>' +
                    'Type: %{customdata.mapping_type}<br>' +
                    'Verified: %{customdata.is_verified}<br>' +
                    'Description: %{customdata.description}<br>' +
                    'Created: %{customdata.created_at}' +
                    '<extra></extra>',
                customdata: data.edges,
                showlegend: true
            };

            data.edges.forEach(edge => {
                const sourceNode = data.nodes.find(n => n.id === edge.source);
                const targetNode = data.nodes.find(n => n.id === edge.target);

                if (sourceNode && targetNode) {
                    const sourceIdx = tradmedNodes.findIndex(n => n.id === edge.source);
                    const targetIdx = icd11Nodes.findIndex(n => n.id === edge.target);

                    connectionLines.x.push(0, 10, null);
                    connectionLines.y.push(sourceIdx * 2, targetIdx * 2, null);
                    connectionLines.z.push(
                        sourceNode.mappings_count * 0.5,
                        targetNode.mappings_count * 0.5,
                        null
                    );
                }
            });

            traces.push(connectionLines);
        }

        return traces;
    }

    createVisualizationLayout(data) {
        return {
            title: {
                text: `3D Mapping Network<br><sub>Total: ${data.stats.total_mappings} mappings | Verified: ${data.stats.verified_mappings} | Avg Confidence: ${(data.stats.avg_confidence * 100).toFixed(1)}%</sub>`,
                font: { size: 16, color: '#ffffff' }
            },
            scene: {
                xaxis: {
                    title: 'TRADMED ← → ICD-11',
                    showgrid: true,
                    gridcolor: '#444444',
                    range: [-2, 12],
                    showbackground: true,
                    backgroundcolor: 'rgba(100, 100, 100, 0.1)'
                },
                yaxis: {
                    title: 'Term Distribution',
                    showgrid: true,
                    gridcolor: '#444444',
                    showbackground: true,
                    backgroundcolor: 'rgba(100, 100, 100, 0.1)'
                },
                zaxis: {
                    title: 'Mapping Frequency',
                    showgrid: true,
                    gridcolor: '#444444',
                    range: [0, Math.max(5, data.nodes.reduce((max, n) => Math.max(max, n.mappings_count), 0) * 0.6)],
                    showbackground: true,
                    backgroundcolor: 'rgba(100, 100, 100, 0.1)'
                },
                bgcolor: 'rgba(0,0,0,0)',
                camera: {
                    eye: { x: 1.25, y: 1.25, z: 1.25 },
                    center: { x: 0, y: 0, z: 0 },
                    up: { x: 0, y: 0, z: 1 }
                }
            },
            paper_bgcolor: 'rgba(0,0,0,0)',
            plot_bgcolor: 'rgba(0,0,0,0)',
            font: { color: '#ffffff', family: 'Arial, sans-serif' },
            showlegend: true,
            legend: {
                x: 0.02,
                y: 0.98,
                bgcolor: 'rgba(0,0,0,0.5)',
                bordercolor: '#ffffff',
                borderwidth: 1,
                font: { color: '#ffffff' }
            },
            margin: { l: 0, r: 0, t: 50, b: 0 }
        };
    }

    createVisualizationConfig() {
        return {
            responsive: true,
            displayModeBar: true,
            modeBarButtonsToRemove: ['pan2d', 'lasso2d'],
            displaylogo: false,
            toImageButtonOptions: {
                format: 'png',
                filename: 'tradmed_icd11_mapping_3d',
                height: 800,
                width: 1200,
                scale: 1
            }
        };
    }

    showNodeDetails(point, nodeType) {
        const customData = point.customdata;
        const content = nodeType === 'TRADMED Terms' ?
            `
                <strong>TRADMED Term</strong><br>
                <strong>Name:</strong> ${point.text}<br>
                <strong>System:</strong> ${customData.system}<br>
                <strong>Type:</strong> ${customData.term_type}<br>
                <strong>Mappings:</strong> ${customData.mappings_count}<br>
                <strong>Description:</strong> ${customData.description || 'No description available'}
            ` :
            `
                <strong>ICD-11 Code</strong><br>
                <strong>Code:</strong> ${customData.code}<br>
                <strong>Label:</strong> ${customData.label}<br>
                <strong>Category:</strong> ${customData.category}<br>
                <strong>Mappings:</strong> ${customData.mappings_count}<br>
                <strong>Description:</strong> ${customData.description || 'No description available'}
            `;

        // Show details in a Bootstrap modal
        const modalId = 'nodeDetailsModal';
        let modal = document.getElementById(modalId);
        if (!modal) {
            modal = document.createElement('div');
            modal.id = modalId;
            modal.className = 'modal fade';
            modal.setAttribute('tabindex', '-1');
            modal.innerHTML = `
                <div class="modal-dialog">
                    <div class="modal-content">
                        <div class="modal-header">
                            <h5 class="modal-title">Term Details</h5>
                            <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                        </div>
                        <div class="modal-body"></div>
                    </div>
                </div>
            `;
            document.body.appendChild(modal);
        }

        modal.querySelector('.modal-body').innerHTML = content;
        const bsModal = new bootstrap.Modal(modal);
        bsModal.show();
    }

    handleVisualizationError(error) {
        this.errorHandler.handleError(error, 'VISUALIZATION_ERROR', 'medium', 'Mapping visualization');
        if (this.plotlyElement) {
            this.plotlyElement.innerHTML = `
                <div class="text-center text-white">
                    <i class="fas fa-exclamation-triangle fa-2x mb-3 text-warning"></i>
                    <h5>Visualization Error</h5>
                    <p>${error.message}</p>
                    <button class="btn btn-outline-light btn-sm mt-2" onclick="mappingVisualizer.loadAndRenderData()">
                        <i class="fas fa-redo me-1"></i>Retry
                    </button>
                </div>
            `;
        }
    }

    setupEventListeners() {
        window.addEventListener('resize', debounce(() => {
            if (this.lastData) {
                this.renderVisualization(this.lastData);
            }
        }, 250));
    }

    startAutoRefresh() {
        // Auto-refresh visualization every 5 minutes
        setInterval(() => {
            this.loadAndRenderData().catch(error => {
                console.warn('Auto-refresh failed:', error);
            });
        }, 300000);
    }
}

// Initialize mapping visualizer when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    if (document.getElementById('mapping3D')) {
        window.mappingVisualizer = new MappingVisualizer();
        window.mappingVisualizer.initialize();
    }
});